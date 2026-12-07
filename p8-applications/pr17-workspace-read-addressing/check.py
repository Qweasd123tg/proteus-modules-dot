"""Ordinary loopback workspace read routing with two test-owned folders."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import tomllib
from urllib.parse import urlencode

TREE = "df224f14a01ac24aaa480e3d6ebd897963753366"
PINS = {
    "cli": "341f261e522f307781631a4226e1c9896154c01a6f7a071b0382af1fabcf889b",
    "reference": "2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c",
    "storage": "9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06",
    "http_helper": "aae020b41e362e6f0b03cd3716987b07a0017681a409f7099d2db7be74959bb1",
}

def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def main():
    a = argparse.ArgumentParser(description=__doc__)
    for name in ("cli","receipt","reference","storage","http-helper","core-source","scratch"):
        a.add_argument("--"+name, type=Path, required=True)
    v = a.parse_args()
    for name, h in PINS.items():
        assert digest(getattr(v, name)) == h, name
    receipt = json.loads(v.receipt.read_bytes())
    assert receipt["tree"] == TREE and receipt["elf_sha256"] == PINS["cli"]
    source = subprocess.check_output(["git", "-C", str(v.core_source.resolve(strict=True)), "show",
                                      TREE + ":examples/configs/proteus.one-component.example.toml"])
    assert hashlib.sha256(source).hexdigest() == "b346c10cfdef6957dfdbd522376a799947413a842a1e77a79bd34a0c0f405cf9"
    h = runpy.run_path(str(v.http_helper.resolve(strict=True)), run_name="http_fixture")
    root = v.scratch.absolute()
    assert not root.exists() and not root.is_symlink()
    h["check_disk"](root.parent)
    root.mkdir(mode=0o700)
    paths = {tag: root / ("workspace-" + tag) for tag in "AB"}
    expected = {"A": "fixture A\n", "B": "fixture B\n"}
    for tag, path in paths.items():
        path.mkdir(mode=0o700)
        (path/"marker.txt").write_text(expected[tag])
    config = tomllib.loads(source.decode())
    config.pop("instructions")
    config["components"]["reference-agent"]["command"] = str(v.reference.resolve(strict=True))
    config["components"]["session-storage"]["command"] = str(v.storage.resolve(strict=True))
    config["tools"]["enabled"] = []
    profile = root/"profile.json"
    profile.write_text(json.dumps(config))
    outs = []
    with h["instance"](root, v.cli.resolve(strict=True), "two-workspaces", profile) as (ask, _, proc):
        sessions = {}
        for tag, path in paths.items():
            opened = ask("POST","/new-session",{"id":tag,"workspace":str(path)})
            assert opened["ok"], opened
            sessions[tag] = opened["output"]["session_dir"]
            assert Path(sessions[tag]).is_relative_to(root)
        assert sessions["A"] != sessions["B"]
        for tag in "ABA":
            q = urlencode({"session_dir":sessions[tag], "path":"marker.txt"})
            result = ask("GET","/workspace/file?"+q)
            assert result["kind"] == "text" and result["text"] == expected[tag], result
            outs.append({"addressed_chat":tag,"fixture_text":result["text"].strip()})
        missing = ask("GET","/workspace/file?path=marker.txt",expected=400)
        assert "session_dir" in missing["error"], missing
        assert proc.poll() is None
    assert all((p/"marker.txt").read_text()==expected[tag] for tag,p in paths.items())
    summary = {"core_tree":TREE,"fixture_pins":PINS,"addressed_reads":outs,"missing_session_http":400,
               "original_files_unchanged":True,"clean_shutdown":True,"model_turns":0}
    (root/"result.json").write_text(json.dumps(summary, indent=2)+"\n")
    print(json.dumps(summary, indent=2))

if __name__ == "__main__":
    main()
