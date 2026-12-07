"""Independent Linux identity sampling for the already owned synthetic chain.

The caller must spawn the reviewed fixture itself and supply its Popen object,
the helper PID from the actual parent trace, and the two independently pinned
executable files. There is no arbitrary PID entrypoint, no cmdline/environ,
network capture, signal, or product/physical-frame evidence here.
"""
from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import re
import select
import stat
import time
from uuid import UUID

PROC = Path('/proc')
MAX_EXE_BYTES = 512 << 20
MAX_KERNEL_RECORD = 4096


def check(ok, why):
    if not ok:
        raise RuntimeError(why)


def read_at(base_fd, name):
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=base_fd)
    with os.fdopen(fd, 'rb') as src:
        data = src.read(MAX_KERNEL_RECORD + 1)
    check(len(data) <= MAX_KERNEL_RECORD, 'oversize kernel record')
    return data


def proc_stat(proc_fd):
    raw = read_at(proc_fd, 'stat')
    # comm is allowed to include a literal closing parenthesis; find its end.
    end = raw.rfind(b')')
    check(end > 0 and raw[end + 1:end + 2] == b' ', 'invalid kernel stat')
    fields = raw[end + 2:].split()
    check(len(fields) >= 20, 'truncated kernel stat')
    return fields[0], int(fields[1]), int(fields[19])


def ready(fd):
    poll = select.poll()
    poll.register(fd, select.POLLIN | select.POLLERR | select.POLLHUP)
    return bool(poll.poll(0))


@dataclass
class Process:
    pid: int
    parent: int
    start_ticks: int
    executable: Path
    sha256: str
    fd: int

    def identity(self):
        return {'pid': self.pid, 'start_ticks': self.start_ticks}

    def exited(self):
        # A pidfd becoming readable proves exit, not wait/reap or a zero status.
        return ready(self.fd)

    def close(self):
        os.close(self.fd)


def inspect(pid, parent, expected, expected_sha):
    check(type(pid) is int and pid > 1 and type(parent) is int and parent > 0, 'bad process scope')
    check(expected.is_absolute() and expected.resolve(strict=True) == expected
          and re.fullmatch(r'[0-9a-f]{64}', expected_sha), 'missing exact executable pin')
    reference = expected.stat()
    check(stat.S_ISREG(reference.st_mode) and 0 < reference.st_size <= MAX_EXE_BYTES,
          'not a bounded expected executable')
    proc_fd = os.open(PROC / str(pid), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        before = proc_stat(proc_fd)
        check(before[0] not in (b'Z', b'X') and before[1] == parent and before[2] > 0,
              'not a live child in the expected chain')
        pfd = os.pidfd_open(pid)
        try:
            check(not ready(pfd) and os.readlink('exe', dir_fd=proc_fd) == str(expected),
                  'not the live pinned executable')
            slot = os.open('exe', os.O_RDONLY | os.O_CLOEXEC, dir_fd=proc_fd)
            with os.fdopen(slot, 'rb') as f:
                observed = os.fstat(f.fileno())
                ident = lambda s: (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns)
                check(ident(observed) == ident(reference), 'executable inode does not match the frozen path')
                digest = hashlib.file_digest(f, 'sha256').hexdigest()
                check(digest == expected_sha and ident(os.fstat(f.fileno())) == ident(observed),
                      'running executable bytes disagree with the pin')
            after = proc_stat(proc_fd)
            check(not ready(pfd) and after[0] not in (b'Z', b'X') and before[1:] == after[1:],
                  'revision of the process identity during observation')
            return Process(pid,parent,after[2],expected,digest,pfd)
        except BaseException:
            os.close(pfd)
            raise
    finally:
        os.close(proc_fd)


class Sample:
    def __init__(self, desktop_child, helper_pid, desktop, desktop_sha, core, core_sha, *, reported_core_pid=None):
        check(desktop_child.poll() is None, 'desktop already exited')
        self.processes = []
        try:
            parent = inspect(desktop_child.pid, os.getpid(), desktop, desktop_sha)
            self.processes.append(parent)
            helper = inspect(helper_pid,parent.pid,desktop,desktop_sha)
            self.processes.append(helper)
            # The frozen helper launches exactly one Core from its main task.
            # Linux lists only current children; ambiguous or absent data refuses.
            fd = os.open(PROC / str(helper.pid),os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
            try:
                try:
                    observed = read_at(fd, f'task/{helper.pid}/children').split()
                except FileNotFoundError:
                    observed = None
            finally:
                os.close(fd)
            self.unique_helper_child_observed = observed is not None
            if observed is None:
                # Some hosts do not expose the children file. A PID explicitly
                # witnessed by the existing controlled helper is only a
                # candidate: still check exact parent, live identity and inode.
                # This fallback does not attest that the helper has no sibling.
                check(type(reported_core_pid) is int, 'no independent Core PID candidate')
                candidate = reported_core_pid
            else:
                check(len(observed) == 1 and observed[0].isdigit(), 'helper has no unique live Core child')
                candidate = int(observed[0])
                check(reported_core_pid is None or candidate == reported_core_pid,
                      'Core PID disagrees with observed child')
            owner = inspect(candidate,helper.pid,core,core_sha)
            self.processes.append(owner)
            check(all(not node.exited() for node in self.processes), 'scope exited during sampling')
            self.monotonic_ns = time.monotonic_ns()
            self.boot_id = str(UUID((PROC/'sys/kernel/random/boot_id').read_text().strip()))
        except BaseException:
            self.close()
            raise

    def snapshot(self):
        data = {'sample_ns':self.monotonic_ns,'boot_id':self.boot_id,
                'unique_helper_child_observed':self.unique_helper_child_observed}
        for key,node in zip(('desktop','helper','core'),self.processes):
            data[key] = node.identity()
            data[key+'_physical_exe'] = str(node.executable)
            data[key+'_sha256'] = node.sha256
        return data

    def exited(self):
        return len(self.processes) == 3 and all(x.exited() for x in self.processes)

    def close(self):
        while self.processes:
            self.processes.pop().close()

    def __enter__(self):
        return self

    def __exit__(self,*_):
        self.close()
