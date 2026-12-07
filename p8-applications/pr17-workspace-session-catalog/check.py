"""Native HTTP: a session list is scoped to the addressed chat's workspace."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
from urllib.parse import urlencode

TREE = "df224f14a01ac24aaa480e3d6ebd897963753366"
PINS = {
    "cli": "341f261e522f307781631a4226e1c9896154c01a6f7a071b0382af1fabcf889b",
    "reference": "2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c",
    "storage": "9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06",
    "helper": "aae020b41e362e6f0b03cd3716987b07a0017681a409f7099d2db7be74959bb1",
    "witness": "be0df87e37dbedd0fd86332903e760362c883867087a5e56a9e1325061791ef7",
}

def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for key in (*PINS, "receipt", "core-source", "scratch"):
        ap.add_argument("--" + key, type=Path, required=True)
    args = ap.parse_args()
    bins = {k: getattr(args, k).resolve(strict=True) for k in PINS}
    assert all(digest(path) == PINS[key] for key, path in bins.items())
    receipt = json.loads(args.receipt.read_bytes())
    assert (receipt["tree"], receipt["elf_sha256"]) == (TREE, PINS["cli"])
    runtime = subprocess.check_output(["git", "-C", str(args.core_source), "show",
                                       TREE + ":examples/modules/component_runtime.py"])
    assert hashlib.sha256(runtime).hexdigest() == "1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048"
    h = runpy.run_path(str(bins["helper"]), run_name="fixture_helper")
    root = args.scratch.absolute()
    assert not root.exists() and not root.is_symlink()
    h["check_disk"](root.parent)
    root.mkdir(mode=0o700)
    (root / "component_runtime.py").write_bytes(runtime)
    (root / "witness.py").write_bytes(bins["witness"].read_bytes())
    spaces = {k: root / ("workspace-" + k) for k in ("A","B")}
    for p in spaces.values():
        p.mkdir(mode=0o700)
    labels = {"A": "fixture new", "B": "fixture muted"}
    cfg = {"active_provider": "fake", "providers": {"fake": {"provider":"fake","model":"fake-tool-model"}},
           "tools": {"enabled":[]}, "modules": {"workflow":"state_fixture","policy":"ask_write","session_storage":"jsonl"},
           "components": {
               "driver": {"command":"/usr/bin/python3","args":["-B",str(root/"witness.py")],"exports":{"workflow":{"state_fixture":{}}}},
               "ref": {"command":str(bins["reference"]),"exports":{"policy":{"ask_write":{}},"model":{"fake":{}}}},
               "storage": {"command":str(bins["storage"]),"exports":{"session_storage":{"jsonl":{}}}}},
           "module_config":{"model":{"fake":{"implementation":"fake"}}}}
    profile = root / "profile.json"
    profile.write_text(json.dumps(cfg))
    session = {}
    uid = {}
    with h["instance"](root, bins["cli"], "workspace-catalog", profile) as (ask, _, proc):
        def open_session(key, space):
            opened = ask("POST","/new-session",{"id":"open-"+key,"workspace":str(spaces[space])})
            assert opened["ok"] and Path(opened["output"]["workspace_path"]) == spaces[space]
            session[key] = Path(opened["output"]["session_dir"])
            assert session[key].is_relative_to(root)
            assert len(set(session.values())) == len(session)
        def q(key):
            return "?" + urlencode({"session_dir":str(session[key])})
        def seed(key):
            sent = ask("POST","/request"+q(key),{"type":"send","id":"seed-"+key,"text":labels[key]})
            assert sent["ok"] and sent["output"]["text"] == "synthetic accepted answer", sent
            view = ask("GET","/conversation"+q(key))
            uid[key] = view["source"]["session_id"]
        open_session("A","A")
        seed("A")
        open_session("A2","A")
        open_session("B","B")
        seed("B")
        assert uid["A"] != uid["B"]
        logs = {k:session[k] / "journal.jsonl" for k in labels}
        checksums = {k:digest(p) for k,p in logs.items()}
        def check_rows(rows, keys):
            assert isinstance(rows,list) and sorted(row["session_id"] for row in rows) == sorted(uid[k] for k in keys), rows
            for key in keys:
                row, = (row for row in rows if row["session_id"] == uid[key])
                assert Path(row["session_dir"]) == session[key] and Path(row["workspace_path"]) == spaces[key], row
                assert row["message_count"] == 2 and row["preview"] == labels[key], row
                assert row["activity"]["running_runs"] == 0 and row["activity"]["status"] == "idle", row
        check_rows(ask("GET","/sessions"), ("A","B"))
        scoped = [("A","A"),("B","B"),("A2","A"),("A","A")]
        for addressed, returned in scoped:
            check_rows(ask("GET","/sessions/current"+q(addressed)), (returned,))
        assert not (session["A2"] / "journal.jsonl").exists()
        assert all(digest(p) == checksums[k] for k,p in logs.items())
        assert proc.poll() is None
    result = {"core_candidate_tree":TREE,"binary_and_helper_sha256":PINS,
              "written_sessions":["A","B"],"global_unique_rows":["A","B"],
              "addressed_scoped_rows":[list(x) for x in scoped],"hidden_empty_draft":"A2",
              "distinct_previews_match_requests":True,"message_count_per_session":2,"idle_rows":True,
              "journals_unchanged_on_catalog_read":True,"empty_draft_has_no_journal":True,"core_exit":0}
    (root/"result.json").write_text(json.dumps(result,indent=2)+"\n")

if __name__ == "__main__":
    main()
