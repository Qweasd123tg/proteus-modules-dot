"""Local Linux Conversation probe: python3 continuity.py OLD_WORKER NEW_WORKER."""

import json
import os
from pathlib import Path
import select
import subprocess
import sys
import tempfile
import uuid


def uid(key):
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, "proteus-session-area-" + key))


def revision(i):
    return {"session_seq": i, "history_revision": i}


def message(key, size):
    return dict(
        id=uid("m" + key), role="User", phase=None, name=None, tool_call_id=None, metadata=None,
        parts=[dict(
            part_id=uid("p" + key), provenance="user", scope="conversation",
            payload={"Text": {"text": f"{key} Привет 🦀\n" + "x" * size}},
        )],
    )


class Worker:
    """Use only component/v1 frames, apart from observing our own child's open files."""

    def __init__(self, exe):
        self.child = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.count = 0

    def __enter__(self):
        try:
            self.call()
            return self
        except BaseException:
            self.child.kill()
            self.child.wait()
            raise

    def __exit__(self, *args):
        try:
            self.child.stdin.close()
            assert self.child.wait(timeout=10) == 0
        finally:
            if self.child.poll() is None:
                self.child.kill()
                self.child.wait()

    def call(self, operation=None, *, error=False, **args):
        rid = f"h:1:{self.count}"
        self.count += 1
        export = dict(slot="session_storage", module_id="conversation")
        if operation is None:
            method = "initialize"
            params = dict(
                protocol_version="proteus.component/v1", component_id="storage-test",
                exports=[dict(
                    **export, contract_version="v1", composition="select_one",
                    module_config={}, host_features=["display_tail"],
                )],
            )
        else:
            method = "execute"
            params = dict(
                export=export, params=dict(operation=operation, **args),
                lineage=dict(root_invocation_id=rid, parent_invocation_id=None, depth=0),
            )
        frame = dict(jsonrpc="2.0", id=rid, method=method, params=params)
        self.child.stdin.write(json.dumps(frame, separators=(",", ":")).encode() + b"\n")
        self.child.stdin.flush()
        assert select.select([self.child.stdout], [], [], 15)[0], operation
        reply = json.loads(self.child.stdout.readline())
        assert reply.get("id") == rid
        assert ("error" in reply) == error, (operation, repr(reply)[:260])
        return reply["error"] if error else reply["result"]

    def files(self, root):
        sizes = []
        for fd in Path(f"/proc/{self.child.pid}/fd").iterdir():
            try:
                name = os.readlink(fd)
                if name.startswith(str(root) + "/") and name.endswith(" (deleted)"):
                    sizes.append(fd.stat().st_size)
            except FileNotFoundError:
                continue
        return sizes

    def commit(self, lease, key, i, size):
        payload = message(key, size)
        commit = dict(
            lease=lease, operation_id=uid("r" + key), expected=revision(i - 1),
            timestamp_ms=1000 + i,
            attribution=dict(execution_id=None, thread_id=uid("thread"), turn_id=None),
            entry=dict(kind="history_mutated", payload=dict(
                previous_revision=i - 1, new_revision=i, mutation="append",
                messages=[payload], compaction=None, tool_results=[],
            )),
        )
        ack = self.call("commit", commit=commit)["ack"]
        assert ack["revision"] == revision(i)
        assert self.call("commit", commit=commit)["ack"] == ack
        return payload


def exercise(writer, reader, size, root, expect_released):
    config, workspace = root / "config", root / "workspace"
    config.mkdir()
    workspace.mkdir()
    sessions, leases, messages, snapshots, trace = [], [], [], [], []
    with Worker(writer) as w:
        for key in ("A", "B"):
            descriptor = w.call(
                "create", config_root=str(config), workspace_path=str(workspace),
                session_id=uid(key), parent_session_id=None,
            )["descriptor"]
            session = descriptor["session"]
            sessions.append(session)
            lease = w.call("acquire_writer", session=session)["lease"]
            leases.append(lease)
            messages.append([w.commit(lease, key, 1, size)])
            snapshots.append(w.call("open_snapshot", session=session)["snapshot"])

        # Same revision, distinct sessions and two independent leases on A.
        a, b = leases
        other_a = w.call("acquire_writer", session=sessions[0])["lease"]
        for lease in (a, a, b):
            w.call("hibernate_writer", lease=lease)
            assert len(w.files(root)) == 1
        for index in (0, 1):
            state = w.call("resume", lease=leases[index])["state"]["conversation"]
            assert state["messages"] == messages[index]
            assert len(w.files(root)) == 1 - index

        w.call("hibernate_writer", lease=a)
        w.call("release_writer", lease=a)
        assert len(w.files(root)) == 1
        messages[0].append(w.commit(other_a, "A2", 2, 125))
        for index, snapshot in enumerate(snapshots):
            pinned = w.call("read_conversation", snapshot=snapshot, point={"kind": "current"})
            assert pinned["conversation"]["messages"] == messages[index][:1]
            w.call("release_snapshot", snapshot=snapshot)
        snapshots[0] = w.call("open_snapshot", session=sessions[0])["snapshot"]
        w.call("release_snapshot", snapshot=snapshots[0])

        # The last lease, unlike the first release above, ends checkpoint ownership.
        w.call("hibernate_writer", lease=other_a)
        before = w.files(root)
        assert len(before) == 1
        w.call("release_writer", lease=other_a)
        after = w.files(root)
        assert after == ([] if expect_released else before), (before, after)
        w.call("resume", lease=other_a, error=True)
        fresh = w.call("acquire_writer", session=sessions[0])["lease"]
        assert w.call("resume", lease=fresh)["state"]["conversation"]["messages"] == messages[0]
        assert not w.files(root)
        count = w.count

    # Reopen both sessions in a different process and compare exact content digests.
    with Worker(reader) as w:
        for index, session in enumerate(sessions):
            lease = w.call("acquire_writer", session=session)["lease"]
            assert w.call("resume", lease=lease)["state"]["conversation"]["messages"] == messages[index]
            current = w.call("open_snapshot", session=session)["snapshot"]
            for field in ("revision", "content_sha256"):
                assert current[field] == snapshots[index][field]
            trace.append((current["revision"], current["content_sha256"]))
        count += w.count
    print(
        f"{writer.name}->{reader.name} payload={size}: {count} exchanges; "
        f"unlinked bytes before/after last release {sum(before)}/{sum(after)}; "
        f"hashes {[r[1][:12] for r in trace]}",
        flush=True,
    )
    return trace


if __name__ == "__main__":
    if len(sys.argv) != 3 or not __debug__:
        raise SystemExit("Run without -O: python3 continuity.py OLD_WORKER NEW_WORKER")
    old, new = (Path(path).resolve(strict=True) for path in sys.argv[1:])
    if old.samefile(new):
        raise SystemExit("Use distinct baseline and candidate workers.")
    for size in (31, 128 * 1024, 1024 * 1024):
        traces = []
        for writer in (old, new):
            for reader in (old, new):
                with tempfile.TemporaryDirectory(prefix="writer-proof-") as tmp:
                    traces.append(exercise(writer, reader, size, Path(tmp).resolve(), writer == new))
        assert all(trace == traces[0] for trace in traces)
