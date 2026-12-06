"""Host-only supplemental checks for the selected synthetic SQLite carrier.

No command exec, wire send, write-capable SQLite open, checkpoint, private user
data or new lock-file creation. Driver owns native children and recovery. Linux
/proc, pidfd and real flock evidence are required, not optional.
"""
from contextlib import ExitStack
import fcntl
import hashlib
import os
from pathlib import Path
import re
import select
import stat
import time
import uuid

HEX = re.compile(r"[0-9a-f]{64}\Z")
BUSY = "session already has an active writer in another process"
INTERVAL = 0.005
CAP = 32 << 20


def require(test, why):
    if not test:
        raise AssertionError(why)


def uuid_string(value):
    x = uuid.UUID(value)
    require(x.int and str(x) == value, "noncanonical selected slot UUID")
    return value


def stable(info):
    return (info.st_dev, info.st_ino)


def canonical(path, *, directory=False, cap=CAP):
    p = Path(path)
    i = p.lstat()
    require(p.is_absolute() and p.resolve(strict=True) == p, "noncanonical fixture path")
    if directory:
        require(stat.S_ISDIR(i.st_mode), "not a canonical fixture directory")
    else:
        require(stat.S_ISREG(i.st_mode) and i.st_nlink == 1 and i.st_size <= cap,
                "nonregular or shared fixture file")
    return i


def sha(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def exited(fd):
    p = select.poll()
    p.register(fd, select.POLLIN)
    return bool(p.poll(0))


def try_flock(fd):
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return False
    fcntl.flock(fd, fcntl.LOCK_UN)
    return True


def lock_entry(value, held_inode):
    p = value.split()
    if len(p) != 9 or p[:1] != ["lock:"] or p[2:5] != ["FLOCK", "ADVISORY", "WRITE"]:
        return False
    try:
        maj, min_, ino = p[6].split(":")
        dev = os.makedev(int(maj, 16), int(min_, 16))
        return (dev, int(ino)) == held_inode and p[7:] == ["0", "EOF"]
    except ValueError:
        return False


def kernel_holds(pid, inode):
    proc = Path(f"/proc/{pid}")
    for fd in (proc / "fd").iterdir():
        try:
            if stable(fd.stat()) != inode:
                continue
            lines = (proc / "fdinfo" / fd.name).read_text().splitlines()
        except FileNotFoundError:
            continue
        if any(lock_entry(line, inode) for line in lines):
            return True
    return False


def direct_children(pid):
    try:
        ids = [int(v) for v in Path(f"/proc/{pid}/task/{pid}/children").read_text().split()]
        if ids:
            return ids
    except FileNotFoundError:
        pass
    # children may legally be empty on this host even before bwrap's child
    # exits; inspect numeric PPid metadata only, not cmds/env or other files.
    out = []
    for peer in Path("/proc").iterdir():
        if not peer.name.isdecimal():
            continue
        try:
            stat_fields = (peer / "stat").read_text().rsplit(")",1)[1].split()
            if int(stat_fields[1]) == pid:
                out.append(int(peer.name))
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            pass
    return out


class LeaseWitness:
    def __init__(self, root, scope, log_id, worker_sha256, db_sha256, *, source_pins=None):
        self.root, self.scope, self.log_id = Path(root), uuid_string(scope), uuid_string(log_id)
        self.database = self.root / scope / log_id / "conversation.sqlite"
        self.lock = self.database.parent.parent / f".{log_id}.write.lock"
        mode = canonical(self.root, directory=True)
        require(mode.st_uid == os.getuid() and not mode.st_mode & 0o077,
                "lease probe requires independent mode0700 private synthetic tree")
        canonical(self.database.parent.parent, directory=True)
        canonical(self.database.parent, directory=True)
        require(HEX.fullmatch(worker_sha256) and HEX.fullmatch(db_sha256), "bad independent digest")
        canonical(self.database)
        require(sha(self.database) == db_sha256, "clone does not match independently pinned SQLite")
        self.before_bytes, self.worker_sha256 = db_sha256, worker_sha256
        self.source_pins = {Path(p): h for p, h in (source_pins or {}).items()}
        self.sources_unchanged()
        self.exit = ExitStack()
        self.raw_inode = stable(canonical(self.lock, cap=64))
        self.fd = os.open(self.lock, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        self.exit.callback(os.close, self.fd)
        try:
            self.same()
            require(try_flock(self.fd), "source copy already owned before intended launch")
        except BaseException:
            self.exit.close()
            raise
        self.peers = {}
        self.owner = None
        self.active_contender = None
        self.samples = []
        self.released_owners = []
        self.refusals = 0

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        self.exit.close()

    def sources_unchanged(self):
        for path, expected in self.source_pins.items():
            canonical(path, cap=128 << 20)
            require(HEX.fullmatch(expected) and sha(path) == expected, "source receipt or donor changed")

    def same(self):
        require(stable(canonical(self.lock, cap=64)) == stable(os.fstat(self.fd)) == self.raw_inode,
                "stable lease inode was replaced")
        require({i.name for i in self.root.iterdir()} == {self.scope}
                and {i.name for i in self.lock.parent.iterdir()} == {self.log_id, self.lock.name},
                "unexpected alternative writable destination")
        canonical(self.database)

    def pin_peer(self, pid):
        if pid in self.peers:
            require(not exited(self.peers[pid]), "tracked process already exited")
            return
        fd = os.pidfd_open(pid)
        try:
            require(sha(f"/proc/{pid}/exe") == self.worker_sha256 and not exited(fd),
                    "visible live peer is not the exact selected ELF")
        except BaseException:
            os.close(fd)
            raise
        self.peers[pid] = fd
        self.exit.callback(os.close, fd)

    def worker_in_tree(self, wrapper_pid, seconds=2):
        """For a bwrap without PID unshare; isolated launcher process only."""
        t = time.monotonic() + seconds
        tried = set()
        while time.monotonic() < t:
            stack = [wrapper_pid]
            visited = set()
            while stack:
                p = stack.pop()
                if p in visited:
                    continue
                visited.add(p)
                require(len(visited) <= 16, "unexpected process tree for a single isolated child")
                try:
                    ino = stable(os.stat(f"/proc/{p}/exe"))
                    if (p, ino) not in tried:
                        tried.add((p, ino))
                        if sha(f"/proc/{p}/exe") == self.worker_sha256:
                            self.pin_peer(p)
                            return p
                except (FileNotFoundError, ProcessLookupError):
                    pass
                stack.extend(direct_children(p))
            time.sleep(INTERVAL)
        raise TimeoutError("exact worker PID unavailable before init")

    def owned(self, label, pid=None):
        self.same()
        mark = re.fullmatch(rb"pid=([1-9][0-9]*)\n", os.pread(self.fd, 64, 0))
        require(mark, "native lease owner diagnostic missing")
        diagnostic = int(mark[1])
        if pid is None:
            pid = diagnostic      # actual harness does not unshare PID
        require(pid == diagnostic, "native diagnostic and host process differ")
        self.pin_peer(pid)
        require(self.owner in (None, pid) and pid not in self.released_owners,
                "unexpected selected writer handoff")
        require(kernel_holds(pid, self.raw_inode) and not try_flock(self.fd),
                "exact ELF does not hold the same kernel flock exclusively")
        self.owner = pid
        self.samples.append({"phase": label, "pid": pid, "exact_elf_pidfd_kernel_flock": True})
        return pid

    def contender(self, pid):
        require(self.owner is not None and pid != self.owner and self.active_contender is None,
                "competing writer must be a distinct new process")
        self.pin_peer(pid)
        self.owned("competing worker alive before its initialize", self.owner)
        require(not kernel_holds(pid, self.raw_inode), "competitor already owns a selected lease")
        self.active_contender = pid

    def refused(self, pid, returncode, error, *, outbound_invocations):
        require(self.active_contender == pid and isinstance(returncode, int) and returncode > 0
                and BUSY in error and outbound_invocations == 0,
                "competitor is not a specifically rejected same-slot initialization")
        require(exited(self.peers[pid]), "competitor refusal sampled before process exit")
        self.owned("contender exited with native busy error", self.owner)
        self.refusals += 1
        self.active_contender = None

    def released(self, label):
        self.same()
        require(self.owner is not None and self.active_contender is None
                and exited(self.peers[self.owner]) and try_flock(self.fd),
                "writer not exited or original lease inode still owned")
        self.released_owners.append(self.owner)
        self.samples.append({"phase": label, "exited_pid": self.owner, "same_inode_available": True})
        self.owner = None

    def observe_without_lease(self, pid):
        """Only for a genuinely implemented explicit observe mode; none today."""
        self.same()
        require(self.owner is None and len(self.released_owners) >= 1 and pid not in self.released_owners,
                "observe was not a distinct post-exit process")
        self.pin_peer(pid)
        require(not kernel_holds(pid, self.raw_inode) and try_flock(self.fd),
                "read-only observer acquired a writer lease")
        self.samples.append({"phase": "explicit observer still alive", "pid": pid,
                             "no_writer_lease_at_probe": True})

    def finish(self, *, expect_main_unchanged=True):
        self.same()
        self.sources_unchanged()
        require(self.owner is None and len(self.released_owners) >= 1 and self.active_contender is None
                and try_flock(self.fd), "unfinished supplemental process proof")
        for suffix in ("-wal", "-journal", "-shm"):
            p = self.database.with_name(self.database.name + suffix)
            if p.exists() or p.is_symlink():
                # Refuse a nonempty WAL rather than assert settled bytes based on
                # main-file-only inspection. No automatic checkpoint.
                state = canonical(p)
                require(suffix == "-shm" or not state.st_size, "nonempty journal/WAL: no cold digest proof")
        after = sha(self.database)
        if expect_main_unchanged:
            require(after == self.before_bytes, "status-only rounds unexpectedly changed main DB")
        return {"stable_existing_lock_inode": list(self.raw_inode), "exact_worker_sha256": self.worker_sha256,
                "busy_competitor_initialization_refusals": self.refusals, "phases": self.samples,
                "distinct_released_native_pids": self.released_owners, "donor_pins_unchanged": True,
                "database_before_sha256": self.before_bytes, "database_after_sha256": after,
                "database_main_bytes_unchanged": after == self.before_bytes}
