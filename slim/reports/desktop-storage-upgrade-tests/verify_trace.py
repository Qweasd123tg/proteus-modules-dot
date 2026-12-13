"""A/B call-trace comparison for two test_storage_upgrade.py files; Python >=3.11.
Profiles, filesystem checks, restart assertions, fingerprints and CLI output are real.
Only subprocess.run and smoke_portable.relocated_http are simulated, not real packages.
"""
from base64 import b64decode
from collections import Counter, defaultdict
from contextlib import contextmanager, redirect_stdout
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from uuid import UUID


def encode(v):
    return json.dumps(v, sort_keys=True, separators=(",", ":"), default=os.fspath)


def digest(v):
    return sha256(encode(v).encode()).hexdigest()


def exercise(script, fault=None):
    script = script.resolve()
    traces = defaultdict(list)
    starts = Counter()
    last = None
    output = StringIO()
    with TemporaryDirectory(prefix="arch27-pair-") as tmp:
        tmp = Path(tmp).resolve()
        for version in ("current", "previous"):
            folder = tmp / version / "bin"
            folder.mkdir(parents=True)
            for name in ("proteus", "proteus-session-storage-module", "proteus-context-pack-module",
                         "proteus-coding-workflow-module", "proteus-policy-pack-module",
                         "proteus-direct-patch-module", "proteus-model-pack-module", "proteus-hook-worker"):
                (folder / name).write_text(version + ":" + name)
        argv = [str(script), "--current", str(tmp / "current"), "--previous", str(tmp / "previous")]

        def log(root, kind, *parameters):
            nonlocal last
            last = root.name
            payload = encode(parameters).replace(str(script), "$SCRIPT")
            payload = payload.replace(str(root), "$LAB").replace(str(tmp), "$PACKAGES")
            traces[root.name].append([kind, json.loads(payload)])

        def broken(root, what):
            return fault == ("tool" if root.name.endswith("-tool") else root.name, what)

        def boot(kind, argv, cwd, env, extra):
            root = cwd.parent
            profile = json.loads(argv[2].read_text())
            storage = profile["modules"]["session_storage"]
            hook = (root / "verify.mjs").read_text() if (root / "verify.mjs").exists() else None
            log(root, kind, argv, cwd, env, extra, profile, hook)
            if argv[0].parent.parent == tmp / "previous":
                assert root.name in ("jsonl", "sqlite") and storage == root.name
                assert profile["module_config"]["session_storage"] == {storage: {"new_conversations": False}}
            else:
                assert argv[0].parent.parent == tmp / "current" and storage == "conversation"
                assert "session_storage" not in profile["module_config"]
            assert bool(hook) == root.name.endswith("-tool")
            return root, storage

        def cli(argv, *, cwd, env, **kwargs):
            root, storage = boot("cli", argv, cwd, env, kwargs)
            folder = root / storage
            folder.mkdir()
            (folder / "session.json").write_text(encode({"session_id": storage}))
            if storage == "conversation":
                owner = folder / ".conversation"
                owner.mkdir()
                (owner / "prepared-conversation.json").write_text("test")
                (owner / "images").mkdir()
                (owner / "rows").write_text(encode([{"role":"user","text":argv[-1],"images":[]}]))
            else:
                (folder / ("journal." + storage)).write_text("retired")
            return SimpleNamespace(returncode=0, stdout="", stderr="")

        @contextmanager
        def server(argv, cwd, env, log_path):
            root, store = boot("server", argv, cwd, env, log_path)
            starts[root.name] += 1
            restart = starts[root.name] == 2
            native, old = root / "conversation", root / root.name
            owner = native / ".conversation"
            cache = native / ".storage-cache-current.json"
            rows = json.loads((owner / "rows").read_text())
            log(root, "startup-cache", cache.exists())
            if restart and broken(root, "lost-history"):
                rows = rows[:1]

            def request(route, body=None):
                parsed = urlsplit(route)
                query = parse_qs(parsed.query)
                body = dict(body or {})
                if parsed.path == "/send" and body["id"] != "effect":
                    assert UUID(body["id"]).version == 4
                    body["id"] = "$UUID4"
                log(root, parsed.path, query, body)
                if parsed.path == "/sessions":
                    dirs = [native, old] if broken(root, "listed") else [native]
                    return [{"session_dir":str(x)} for x in dirs]
                if parsed.path == "/resume":
                    if body["id"] == "old":
                        assert body["session_dir"] == str(old)
                        if broken(root, "changed"):
                            (old / ("journal." + root.name)).write_text("changed")
                        if broken(root, "converted"):
                            (old / ".conversation").mkdir()
                        return {"ok": broken(root, "accepted")}
                    assert body["session_dir"] == str(native)
                    return {"ok": not (restart and broken(root, "restart")), "output":body}
                if parsed.path == "/send":
                    assert body["session_dir"] == str(native)
                    images = []
                    if body["id"] == "effect":
                        (cwd / "smoke.txt").write_text("wrong" if broken(root, "effect") else "smoke\n")
                        answer = "missing" if broken(root, "hook") else "MIGRATED_HOOK_SUCCESS"
                    else:
                        [photo] = body["images"]
                        data = b64decode(photo["data"])
                        identity = sha256(data).hexdigest()
                        path = owner / "images" / identity
                        path.write_bytes(b"wrong" if restart and broken(root, "png") else data)
                        images.append({"id":identity, "path":str(path)})
                        existing = [item["id"] for row in rows for item in row["images"]] + [identity]
                        answer = f"Images received: {len(existing)} " + ",".join(existing)
                    rows.extend([{"role":"user", "text":body["text"], "images":images},
                                 {"role":"assistant","text":answer,"images":[]}])
                    (owner / "rows").write_text(encode(rows))
                    return {"ok":True, "output":{"text":answer}}
                assert parsed.path in ("/history", "/history/page")
                assert query == {"session_dir":[str(native)]}
                session_id = "stale" if broken(root, "cache") else store
                cache.write_text(encode({"source":{"session":{"session_id":session_id}}, "value":rows}))
                if parsed.path == "/history/page":
                    return {"start":0, "total":len(rows) + int(broken(root,"page")), "messages":rows}
                return json.loads(encode(rows))

            yield request
            if restart and broken(root, "journal"):
                (native / "journal.sqlite").write_text("wrong")
            if restart and broken(root, "binary"):
                (tmp / "current" / "bin" / "proteus").write_text("new generation")
            log(root, "stop")

        fake = SimpleNamespace(relocated_http=server)
        with patch.dict(sys.modules, {"smoke_portable":fake}), patch("subprocess.run",cli), \
                patch.object(sys, "argv", argv), redirect_stdout(output):
            try:
                runpy.run_path(str(script), run_name="__main__")
            except AssertionError as exc:
                if fault is None:
                    raise
                frame = exc.__traceback__
                while frame.tb_next:
                    frame = frame.tb_next
                assert Path(frame.tb_frame.f_code.co_filename).resolve() == script, "unexpected mock failure"
                assert not output.getvalue(), "partial report on failure"
                line = script.read_text().splitlines()[frame.tb_lineno - 1].strip()
                return [frame.tb_frame.f_code.co_name, line]
        if fault:
            raise RuntimeError(f"{fault} was missed, last lane: {last}")
    return dict(traces), output.getvalue()


def counts(traces):
    return dict(Counter(item[0] for lane in traces.values() for item in lane))


def main():
    if not __debug__:
        raise SystemExit("Disable -O to run all assertions")
    before, after = map(Path, sys.argv[1:])
    assert before.read_bytes().split(b"def main():")[0] == after.read_bytes().split(b"def main():")[0]
    old, old_result = exercise(before)
    new, new_result = exercise(after)
    assert list(old) == ["jsonl","jsonl-tool","sqlite","sqlite-tool"]
    assert list(new) == ["jsonl","sqlite","conversation-tool"]
    assert old["jsonl-tool"] == old["sqlite-tool"] == new["conversation-tool"]
    assert old_result == new_result
    report = json.loads(new_result)
    assert list(report) == ["sha256","jsonl","sqlite"]
    for lane in ("jsonl","sqlite"):
        assert old[lane] == new[lane]
        assert [x[1] for x in new[lane] if x[0] == "startup-cache"] == [[False],[False]]
        assert report[lane] == {"tool_and_hook_after_restart":True, "retired_journal_rejected":True,
                                "cold_resume":True, "verified_images":2, "unchanged":True}
    assert [x[1] for x in new["conversation-tool"] if x[0] == "startup-cache"] == [[False],[False]]
    failures = {}
    for lane in ("jsonl","sqlite","tool"):
        faults = ["restart","cache","page","lost-history","journal"]
        faults += (["effect","hook","binary"] if lane == "tool" else
                   ["listed","accepted","changed","converted","png"])
        for key in faults:
            actual = exercise(after, (lane,key))
            assert actual == exercise(before,(lane,key)), (lane,key)
            failures[lane + ":" + key] = actual
    print(json.dumps({
        "scope":"Python harness only; synthetic subprocess.run + relocated_http",
        "pre_main_source_equal":True, "report_bytes_equal":True,
        "before_calls":counts(old), "after_calls":counts(new),
        "before_lane_sha256":{k:digest(v) for k,v in old.items()},
        "after_lane_sha256":{k:digest(v) for k,v in new.items()},
        "failure_pairs":len(failures), "same_rejection_source":failures,
    }, indent=2))


if __name__ == "__main__":
    main()

