#!/usr/bin/env python3
"""Test ordinary saved JSONL history across writer-worker replacement in scratch."""
import argparse
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import secrets
import select
import shutil
import subprocess
import tempfile
import tomllib
from urllib.parse import urlencode, urlsplit
from urllib.request import ProxyHandler, Request, build_opener

CORE = "1c938bd2da38d3995ad31fe9306df8b72bbe460b"
ARTIFACTS = {
    "cli": "dfb18848808f2bd19347c79bc935483134cd9b7b79458b0490ba9f5dac158c37",
    "reference": "2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c",
    "stock": "cd13bed8bcaf8cbdec33db9e7eff2f759e06009e539b926bb84129c329e4da10",
    "patched": "9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06",
}
PROMPTS = ("Synthetic history: 01", "Synthetic history: 02 — сохранено", "Synthetic continuation: 03")
ANSWER = "Fake final answer."

def require(value, message):
    if not value:
        raise RuntimeError(message)

def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

@contextmanager
def start(cli, work, config, label):
    env = dict(PATH="/usr/bin:/bin", LANG="C", TZ="UTC", **{
        k: str(work) for k in ("HOME", "TMPDIR", "XDG_CONFIG_HOME", "XDG_CACHE_HOME",
                               "XDG_STATE_HOME", "XDG_DATA_HOME", "PROTEUS_HOME")
    })
    token = secrets.token_hex(24)
    args = [str(cli), "--config", str(config), "--cwd", str(work), "--new-session",
            "server", "http", "--host", "127.0.0.1", "--port", "0", "--token", token, "--ready-stdout"]
    opener = build_opener(ProxyHandler({}))
    with (work / (label + ".log")).open("w+") as err, subprocess.Popen(
        args, cwd=work, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=err
    ) as proc:
        try:
            require(select.select([proc.stdout], [], [], 10)[0], "missing HTTP readiness")
            ready = json.loads(proc.stdout.readline())
            url = urlsplit(ready["origin"])
            require(ready["type"] == "http_ready" and url.scheme == "http" and url.hostname == "127.0.0.1",
                    "not an isolated HTTP origin")
            def request(route, data=None):
                payload = None if data is None else json.dumps(data).encode()
                headers = {"Authorization": "Bearer " + token, "Content-Type": "application/json"}
                return opener.open(Request(ready["origin"] + route, data=payload, headers=headers), timeout=10)
            yield request
            with request("/shutdown", {}):
                pass
            require(proc.wait(timeout=10) == 0, "HTTP Core did not exit cleanly")
        except Exception:
            err.seek(0)
            message = err.read()[-1200:]
            if message:
                print(message)
            raise
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=4)

def get(request, path, data=None):
    with request(path, data) as f:
        return json.load(f)

def resume(request, session):
    with request("/resume/stream", {"id": "resume", "session_dir": str(session)}) as f:
        frames = [json.loads(line) for line in f.read(500_000).splitlines() if line]
    terminal = [frame["response"] for frame in frames if frame["type"] == "finished"]
    require(len(terminal) == 1 and terminal[0]["ok"], "resume not completed")
    require(terminal[0]["output"]["session_dir"] == str(session), "resume selected different path")
    entries = [x for x in get(request, "/sessions") if x["session_dir"] == str(session)]
    require(len(entries) == 1 and entries[0]["session_id"], "saved session missing from roster")
    return entries[0]["session_id"]

def page(request, session):
    addr = "?" + urlencode({"session_dir": str(session)})
    rows = get(request, "/history/page" + addr)
    require(rows["start"] == 0 and rows["total"] == len(rows["messages"]), "test did not get all display rows")
    return {"rows": rows["messages"], "revision": rows["revision"]}

def send(request, session, prompt, index):
    p = get(request, "/send", {"session_dir": str(session), "id": f"message-{index}", "text": prompt})
    require(p["ok"] and p["output"]["text"].startswith(ANSWER), f"unexpected fake response: {p}")
    return p["output"]["text"]

def expected(rows, prompts, answers):
    require([(x["role"], x["text"]) for x in rows] == [(r, t) for q, a in zip(prompts, answers, strict=True) for r, t in (("user", q), ("assistant", a))],
            "lost, repeated or reordered transcript row")
    ids = [x["message_id"] for x in rows]
    require(all(ids) and len(set(ids)) == len(ids), "lost or repeated canonical message IDs")

def scenario(a, template, first, second):
    with tempfile.TemporaryDirectory(dir=a.scratch, prefix="synthetic-jsonl-") as tmp:
        work = Path(tmp)
        profile = work / "isolated.json"
        cfg = tomllib.loads(template.decode())
        cfg.pop("instructions", None)
        cfg["components"]["reference-agent"]["command"] = str(a.reference)
        def select_worker(name):
            cfg["components"]["session-storage"]["command"] = str(getattr(a, name))
            profile.write_text(json.dumps(cfg))
        select_worker(first)
        with start(a.cli, work, profile, "seed") as req:
            bootstrap = get(req, "/bootstrap")
            session = Path(bootstrap.get("session_dir") or get(req, "/new-session", {"id": "fresh"})["output"]["session_dir"])
            require(session.is_relative_to(work), "session escapes scratch")
            answers = [send(req, session, prompt, i) for i, prompt in enumerate(PROMPTS[:2])]
            base = page(req, session)
            expected(base["rows"], PROMPTS[:2], answers)
            initial = resume(req, session)
        journal = session / "journal.jsonl"
        before = journal.read_bytes()
        select_worker(second)
        with start(a.cli, work, profile, "replacement") as req:
            cold = page(req, session)
            rebound = resume(req, session)
            require(cold["rows"] == base["rows"] and journal.read_bytes() == before, "read changed existing saved state")
            answers.append(send(req, session, PROMPTS[2], 2))
            new = page(req, session)
            expected(new["rows"], PROMPTS, answers)
            require(new["rows"][:len(base["rows"])] == base["rows"], "append changed existing canonical display rows")
        appended = journal.read_bytes()
        require(len(appended) > len(before) and appended.startswith(before), "append did not preserve existing journal")
        select_worker(first)
        with start(a.cli, work, profile, "back") as req:
            remounted = page(req, session)
            again = resume(req, session)
            require(remounted["rows"] == new["rows"] and journal.read_bytes() == appended, "cold re-read changed saved history")
        require(journal.read_bytes() == appended, "shutdown changed completed journal")
        ids = [initial, rebound, again]
        require(ids[0] and len(set(ids)) == 1, "session ID changed across worker switches")
        return dict(seeded_messages=len(base["rows"]), final_messages=len(new["rows"]),
                    same_session_id=True, old_bytes_are_prefix=True,
                    both_cold_reads_preserved_journal=True, message_ids_and_order_preserved=True)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in (*ARTIFACTS, "core-source", "scratch"):
        p.add_argument("--" + key, type=Path, required=True)
    a = p.parse_args()
    for n, pin in ARTIFACTS.items():
        f = getattr(a, n).resolve(strict=True)
        require(digest(f) == pin, f"wrong binary: {n}")
        setattr(a, n, f)
    a.scratch = a.scratch.resolve(strict=True)
    require(shutil.disk_usage(a.scratch).free >= (2 << 30) + (48 << 20), "not enough scratch space")
    require(shutil.disk_usage("/tmp").free >= 2 << 30, "temporary space below floor")
    template = subprocess.check_output(["git", "-C", str(a.core_source), "cat-file", "blob",
                                        CORE + ":examples/configs/proteus.one-component.example.toml"],
                                       env={"PATH":"/usr/bin:/bin","GIT_NO_LAZY_FETCH":"1",
                                            "GIT_CONFIG_NOSYSTEM":"1",
                                            "GIT_CONFIG_GLOBAL":"/dev/null"}, timeout=10)
    out = {f"{x}->{y}->{x}": scenario(a, template, x, y)
           for x, y in (("stock", "patched"), ("patched", "stock"))}
    print(json.dumps(dict(core_tree=CORE, binaries=ARTIFACTS, cases=out), indent=2))

if __name__ == "__main__":
    main()
