#!/usr/bin/env python3
"""UNRUN: exact old worker admission proof; only the sealed synthetic PR05e donor."""
from contextlib import contextmanager
from pathlib import Path
import argparse
import fcntl
import hashlib
import json
import os
import select
import shutil
import stat
import subprocess
import tempfile
import time
import uuid

WORKER_SHA = "0e7f508f3695a9c76d10da707ffa7d3520aa563910214ec09d8fbe4fae029686"
PNG_SHA = "65e026af82b2281370223745ad5c8f35f71344c0bc35d2d00b35809c81f45d8a"
PROBE_FIELD = "migration_activation"
WORKSPACE = "/fixture/workspace"
CONFIG = "/fixture/config"
KEY = "fixture|workspace"
EXPECTED_REVISION = {"session_seq": 16, "history_revision": 4}
CASES = {
    "jsonl": (
        "d45c2049-7959-43c9-9b43-35c27312eb82", "5156367234",
        "3a3a076bbdd93fcaf40ec289a3eb63ca8a103985a9d34ee4c86b70d7e60e74ab",
        "2a8998f74e92ae0904ffa1be48b0cb94531a23cefe894e42702c96fc95fa5ac4",
        "2c7c2e5cafcd6bcdbda6049ce4b1266ef3d9738027fc4a9e736fd330b5e861b3",
        ("0ebf7519ab5f5435b4e54bcf9d107285108a2e3011a19fb17baef28b24672533",
         "169b83cd707ad2a6661c1b68c04db0566ebd07fc6f8b198e1d48185f7c187fc3"),
    ),
    "sqlite": (
        "fe70bb6c-1386-4407-be22-2b869edeb4ee", "9445632238",
        "706d8dc2708efd48abae2dd874220a2dd32c7b0caa7a245a87e13cfec6ffaea1",
        "0fbd767201516ed0d8d10062f0a6196d034ea345ebb47ca8049ba07d7277ea94",
        "bf2e14fc4e6d8d8a0e99736c3c2ca78a69526222226d1db229885f32484430f4",
        ("893247f8c1da3b2197fa33b2ad69eaa03a78625f00f48536d7709262e8a5dec0",
         "388762074d43d1e7ea71ebfa7ca90cc8e36e0b626acc8fdd3d778ed6637cc639"),
    ),
}
META_DEFAULT = "35ffa1a735b3b2e2b6adf2c53b100d002f7e8940c44b1b933ac8e092aae6654e"
LIMIT = 4 << 20


def require(condition, detail):
    if not condition:
        raise AssertionError(detail)


def sha(path, limit=LIMIT):
    s = path.lstat()
    require(stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and s.st_size <= limit,
            "expected bounded regular single-link synthetic file")
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def encoded(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_new(path, data):
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "wb") as out:
        out.write(data)
        out.flush()
        os.fsync(out.fileno())


class Peer:
    def __init__(self, proc, backend, label, log):
        self.process, self.backend, self.label, self.log = proc, backend, label, log
        self.seq, self.buffer = 0, bytearray()

    def wire(self, operation=None, **args):
        invocation = f"h:51:{self.seq}"
        self.seq += 1
        if operation is None:
            method = "initialize"
            params = dict(
                protocol_version="v3", component_id="legacy-activation-fence-fixture",
                exports=[dict(slot="session_storage", module_id=self.backend,
                              contract_version="v2", composition="select_one",
                              host_features=[], module_config={})],
            )
        else:
            method = "execute"
            params = dict(
                export=dict(slot="session_storage", module_id=self.backend),
                lineage=dict(root_invocation_id=invocation, parent_invocation_id=None, depth=0),
                params=dict(operation=operation, **args),
            )
        request = dict(jsonrpc="2.0", id=invocation, method=method, params=params)
        self.process.stdin.write(encoded(request) + b"\n")
        self.process.stdin.flush()
        deadline = time.monotonic() + 8
        while True:
            split = self.buffer.find(b"\n")
            if split >= 0:
                response = json.loads(bytes(self.buffer[:split]))
                del self.buffer[:split + 1]
                require(response.get("id") == invocation and response.get("jsonrpc") == "2.0",
                        "uncorrelated legacy worker response")
                self.log.write(encoded({"peer": self.label, "request": request, "response": response}) + b"\n")
                self.log.flush()
                return response
            remaining = deadline - time.monotonic()
            if remaining <= 0 or not select.select([self.process.stdout], [], [], remaining)[0]:
                raise TimeoutError(f"legacy worker timed out ({self.label}, {operation})")
            part = os.read(self.process.stdout.fileno(), 65536)
            require(part, f"legacy worker exited before reply ({self.label}, {operation})")
            self.buffer.extend(part)
            require(len(self.buffer) <= LIMIT, "legacy response exceeds fixture limit")

    def ok(self, operation=None, **args):
        result = self.wire(operation, **args)
        require("result" in result and "error" not in result, result)
        return result["result"]

    def denied(self, operation, reason, **args):
        result = self.wire(operation, **args)
        require("result" not in result and result.get("error", {}).get("code") == -32000, result)
        msg = result["error"]["message"]
        require(reason in msg, (reason, msg))
        return msg


@contextmanager
def actor(worker, area, backend, label, log):
    cmd = [
        "/usr/bin/bwrap", "--die-with-parent", "--dev", "/dev", "--proc", "/proc",
        "--ro-bind", "/usr", "/usr", "--symlink", "usr/lib", "/lib",
        "--symlink", "usr/lib64", "/lib64", "--symlink", "usr/bin", "/bin",
        "--ro-bind", str(worker), "/runner/old-worker",
        "--bind", str(area), "/fixture", "--chdir", WORKSPACE, "--clearenv",
        "--setenv", "PATH", "/usr/bin", "--setenv", "HOME", "/fixture", "--",
        "/runner/old-worker",
    ]
    stderr = tempfile.TemporaryFile(dir=area.parent)
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=stderr)
    try:
        p = Peer(proc, backend, label, log)
        exports = p.ok()["exports"]
        require(len(exports) == 1 and exports[0]["module_id"] == backend and
                exports[0]["slot"] == "session_storage" and exports[0]["contract_version"] == "v2",
                "wrong stock worker export")
        yield p
        proc.stdin.close()
        require(proc.wait(timeout=6) == 0, "legacy actor exit was not graceful")
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=6)
        if not proc.stdin.closed:
            proc.stdin.close()
        proc.stdout.close()
        stderr.seek(0)
        diagnostic = stderr.read(65536)
        stderr.close()
        if diagnostic:
            log.write(encoded({"peer": label, "stderr": diagnostic.decode("utf-8", "replace")}) + b"\n")
            log.flush()


def get_donor(root, backend):
    sid, slot, ctrl, journal, meta, extra = CASES[backend]
    require(f"{uuid.UUID(sid).int % 10_000_000_000:010d}" == slot, "unexpected donor identity")
    found = list((root / f"http-{backend}" / "sessions").glob(f"*/{slot}/session.json"))
    require(len(found) == 1, "expected one exact synthetic PR05e donor")
    src = found[0].parent
    require(src == src.resolve(strict=True) and src.is_relative_to(root), "donor path alias")
    controls = src.parent / f".{slot}.storage-control.json"
    stable = {"session.json": meta, f"journal.{backend}": journal, f"images/{PNG_SHA}": PNG_SHA}
    stable[".storage-metadata.json"] = {"jsonl":"a4807902c168cd2ff3fc51995aff38af7b802ff70ac8f0f124b75d848303b61f", "sqlite":"9f7e0aba7a234eb693780f6d2b0a86e0d9fd328860769b6ecb322033e21fe062"}[backend]
    stable.update({f".metadata-objects/{h}.json": h for h in (*extra, META_DEFAULT)})
    require(all(sha(src / name) == digest for name, digest in stable.items()), "source byte pins")
    require(sha(controls) == ctrl, "old control pin")
    require(not any((src / f"journal.sqlite{suffix}").exists() for suffix in ("-wal", "-shm", "-journal")),
            "do not use a live donor")
    return src, controls, stable


def replica(area, donor_contents, slot, stable, legacy_control, *, control_name):
    area.mkdir(mode=0o700)
    (area / "workspace").mkdir(mode=0o700)
    root = area / "config" / "sessions" / KEY
    target = root / slot
    target.mkdir(parents=True, mode=0o700)
    for name, digest in stable.items():
        source = donor_contents / name
        require(sha(source) == digest, ("copy source changed", name))
        dest = target / name
        dest.parent.mkdir(exist_ok=True, mode=0o700)
        write_new(dest, source.read_bytes())
        require(not os.path.samefile(source, dest) and sha(dest) == digest, ("independent replica", name))
    control = root / control_name
    write_new(control, legacy_control)
    sync_dir(root)
    return target, control


def unchanged(slot, stable):
    require(all(sha(slot / name) == digest for name, digest in stable.items()),
            "journal, attachment, or metadata object bytes changed")
    # Quiescent read-only SQLite can leave a lock-only SHM and a zero-length WAL.
    # A non-empty WAL or rollback journal here would invalidate the main-file-only seal.
    wal, shm, rollback = [slot / f"journal.sqlite{x}" for x in ("-wal", "-shm", "-journal")]
    require(not rollback.exists(), "unexpected SQLite rollback journal")
    require(not wal.exists() or (wal.is_file() and not wal.is_symlink() and wal.stat().st_size == 0),
            "nonempty SQLite WAL at closed-copy seal")
    require(not shm.exists() or (shm.is_file() and not shm.is_symlink() and shm.stat().st_size <= 1 << 20),
            "unexpected SQLite SHM shape")


def probe_backend(worker, donor_root, output, backend, log):
    sid, short, original_control_hash, *_ = CASES[backend]
    donor, donor_control, stable = get_donor(donor_root, backend)
    old_control = donor_control.read_bytes()
    control_name = donor_control.name
    case = output / backend
    case.mkdir(mode=0o700)
    area = case / "activation-replica"
    slot, control = replica(area, donor, short, stable, old_control, control_name=control_name)
    virtual_dir = f"{CONFIG}/sessions/{KEY}/{short}"
    args = dict(config_root=CONFIG, workspace_path=WORKSPACE,
                session_id=sid, parent_session_id=json.loads((slot / "session.json").read_bytes()).get("parent_session_id"))

    with actor(worker, area, backend, "original-owner", log) as owner:
        opened = owner.ok("open", path=virtual_dir)["descriptor"]
        require(opened["session"]["session_id"] == sid and opened["local_path"] == virtual_dir,
                "old Open did not read pinned identity")
        session = opened["session"]
        old_create = owner.ok("create", **args)["descriptor"]["session"]
        require(old_create == session, "same-id Create must resolve the target before retirement")
        one = owner.ok("acquire_writer", session=session)
        two = owner.ok("acquire_writer", session=session)
        require(one["result"] == two["result"] == "writer" and one["revision"] == two["revision"] == EXPECTED_REVISION,
                "old Acquire did not read both final revisions")
        require(one["lease"]["token"] != two["lease"]["token"] and one["lease"]["generation"] == two["lease"]["generation"],
                "expected two tokens on the same old writer")
        with actor(worker, area, backend, "independent-contender", log) as other:
            other.denied("acquire_writer", "active writer in another process", session=session)
            require(owner.ok("release_writer", lease=one["lease"]) == {"result": "done"}, "release one")
            other.denied("acquire_writer", "active writer in another process", session=session)
            require(owner.ok("release_writer", lease=two["lease"]) == {"result": "done"}, "release two")
            next_owner = other.ok("acquire_writer", session=session)
            require(next_owner["revision"] == EXPECTED_REVISION, "cold takeover lost source records")
            require(other.ok("release_writer", lease=next_owner["lease"]) == {"result": "done"}, "release last")

    unchanged(slot, stable)
    require(sha(control) == original_control_hash, "legacy acquisition unexpectedly rewrote control values")
    guard_path = slot.parent / f".{short}.write.lock"
    require(guard_path.is_file() and not guard_path.is_symlink(), "old slot lock must exist")
    with guard_path.open("r+b") as guard:
        fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with actor(worker, area, backend, "guard-held-before-marker", log) as reader:
            reader.denied("acquire_writer", "active writer in another process", session=session)
            snapshot = reader.ok("open_snapshot", session=session)["snapshot"]
            require(snapshot["revision"] == EXPECTED_REVISION and len(snapshot["content_sha256"]) == 64,
                    "final canonical source boundary")
            require(reader.ok("release_snapshot", snapshot=snapshot) == {"result": "done"}, "release snapshot")
        require(sha(control) == original_control_hash, "final control drift")
        unchanged(slot, stable)
        # Proposed data shape, not a valid new-runtime pointer. This deliberately
        # contains no usable destination path or backing carrier. Its only
        # purpose is this compatibility assay against strict old parsing.
        fields = json.loads(control.read_bytes())
        fields[PROBE_FIELD] = dict(version=1, state="activated_fixture",
                                   source_generation=fields["generation"],
                                   source_session_id=sid,
                                   source_revision=snapshot["revision"],
                                   source_content_sha256=snapshot["content_sha256"],
                                   destination_incarnation=str(uuid.uuid5(uuid.UUID(sid), "no-real-destination")),
                                   destination_seal_sha256=hashlib.sha256(b"no real destination in old-worker probe").hexdigest())
        temp = control.with_name(control.name + ".proposed-fixture-temp")
        write_new(temp, encoded(fields))
        os.replace(temp, control)  # scope: activation replica, never sealed donor
        sync_dir(control.parent)
        activation_sha = sha(control)
    # Guard is no longer held; a lock denial would NOT prove retirement.
    with actor(worker, area, backend, "unmodified-old-after-unlock", log) as old:
        rejected = {
            "open": old.denied("open", f"unknown field `{PROBE_FIELD}`", path=virtual_dir),
            "create_same_id": old.denied("create", f"unknown field `{PROBE_FIELD}`", **args),
            "acquire_saved_locator": old.denied("acquire_writer", f"unknown field `{PROBE_FIELD}`", session=session),
        }
    unchanged(slot, stable)
    require(sha(control) == activation_sha, "old worker changed activation")
    # Restore access in a separate physical tree from exact activated contents
    # plus the saved old metadata. Never remove the marker from activation-replica.
    rollback = case / "rollback-metadata-replica"
    copy, copy_control = replica(rollback, slot, short, stable, old_control, control_name=control_name)
    with actor(worker, rollback, backend, "separate-rollback-replica", log) as old:
        restored = old.ok("open", path=virtual_dir)["descriptor"]["session"]
        require(restored == session, "rollback fixture identity mismatch")
        again = old.ok("acquire_writer", session=restored)
        require(again["revision"] == EXPECTED_REVISION, "rollback fixture boundary")
        require(old.ok("release_writer", lease=again["lease"]) == {"result": "done"}, "rollback release")
    unchanged(copy, stable)
    require(sha(copy_control) == original_control_hash and sha(control) == activation_sha,
            "rollback or active control bytes drifted")
    require(get_donor(donor_root, backend) == (donor, donor_control, stable), "original donor changed")
    return dict(backend=backend, release_before_retirement_proved=True,
                held_guard_did_block_old_writer=True, retired_old_decisions=rejected,
                source_revision=snapshot["revision"], source_content_sha256=snapshot["content_sha256"],
                source_control_sha256=original_control_hash, proposed_activation_sha256=activation_sha,
                original_and_replica_journal_blobs_exact=True,
                sqlite_lock_only_sidecars_ignored=(backend=="sqlite"),
                separate_rollback_metadata_copy_verified=True,
                new_writer_validated=False, route_cutover_validated=False)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--worker", required=True, type=Path)
    p.add_argument("--donor", required=True, type=Path)
    p.add_argument("--approved-run-synthetic", action="store_true")
    a = p.parse_args()
    require(a.approved_run_synthetic, "only execute after reviewer approves isolated synthetic run")
    base = Path(__file__).resolve().parent
    worker, donor = a.worker.resolve(strict=True), a.donor.resolve(strict=True)
    require(worker == a.worker and donor == a.donor and sha(worker, 96 << 20) == WORKER_SHA, "exact old worker required")
    require(not donor.is_relative_to(base) and not base.is_relative_to(donor), "donor and scratch must be independent")
    require(shutil.disk_usage(base).free > 2**31 + 32 * 2**20 and
            shutil.disk_usage("/tmp").free > 562036736, "disk headroom")
    out = Path(tempfile.mkdtemp(prefix="synthetic-fence-run.", dir=base))
    with (out / "stdio.ndjson").open("xb") as log:
        findings = [probe_backend(worker, donor, out, b, log) for b in ("jsonl", "sqlite")]
    report = dict(exact_old_worker_sha256=WORKER_SHA, synthetic_only=True,
                  activation_marker_is_proposed=True, cases=findings)
    write_new(out / "summary.json", encoded(report) + b"\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
