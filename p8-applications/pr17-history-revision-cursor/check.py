"""Loopback history paging and revision refresh with a disposable chat."""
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
    config = tomllib.loads(source.decode())
    config.pop("instructions")
    config["components"]["reference-agent"]["command"] = str(v.reference.resolve(strict=True))
    config["components"]["session-storage"]["command"] = str(v.storage.resolve(strict=True))
    config["tools"]["enabled"] = []
    profile = root/"profile.json"
    profile.write_text(json.dumps(config))
    def get(ask, route, session, expected=200, **params):
        return ask("GET", route+"?"+urlencode({"session_dir":session, **params}), expected=expected)

    def projection(ask, session):
        full = get(ask,"/history",session)
        tail = get(ask,"/history/page",session)
        assert tail["total"] == len(full) and len(full) > 50
        rev = tail["revision"]
        old = get(ask,"/history/page",session,before=tail["start"],revision=rev)
        turns = get(ask,"/history/turns",session,revision=rev)
        assert tail["start"] == len(full)-50 and tail["messages"] == full[-50:]
        assert old["start"] == 0 and old["revision"] == rev and old["total"] == len(full)
        assert old["messages"] + tail["messages"] == full
        assert turns["revision"] == rev and turns["total"] == len(full)
        assert turns["user_rows"] == [i for i,row in enumerate(full) if row["role"]=="user"]
        return full, tail

    with h["instance"](root, v.cli.resolve(strict=True), "writer", profile) as (ask, _, proc):
        opened = ask("POST","/new-session",{"id":"fixture"})
        assert opened["ok"], opened
        session = opened["output"]["session_dir"]
        assert Path(session).is_relative_to(root)
        journal = Path(session)/"journal.jsonl"
        def send(i):
            result = ask("POST","/request?"+urlencode({"session_dir":session}),
                         {"type":"send","id":f"send-{i:02}","text":f"synthetic row {i:02}"})
            assert result["ok"], result
        for i in range(27):
            send(i)
        before_reads = digest(journal)
        first, cursor = projection(ask,session)
        assert digest(journal) == before_reads
        send(27)
        after_append = digest(journal)
        assert after_append != before_reads
        def retained_page(ask):
            page = get(ask,"/history/page",session,before=cursor["start"],revision=cursor["revision"])
            assert page["revision"] == cursor["revision"] and page["total"] == len(first)
            assert page["start"] == 0 and page["messages"] == first[:cursor["start"]]
            return page
        retained = retained_page(ask)
        missing = get(ask,"/history/page",session,400,before=cursor["start"],revision="0"*64)
        assert "history revision changed" in missing["error"], missing
        latest, tail = projection(ask,session)
        assert tail["revision"] != cursor["revision"] and latest[:len(first)] == first
        assert [r["text"] for r in latest if r["role"]=="user"] == [f"synthetic row {i:02}" for i in range(28)]
        assert digest(journal) == after_append and proc.poll() is None

    with h["instance"](root,v.cli.resolve(strict=True),"reader",profile) as (ask,_,proc):
        cold, cold_tail = projection(ask,session)
        assert cold == latest and cold_tail == tail
        assert retained_page(ask) == retained
        assert digest(journal) == after_append and proc.poll() is None
    assert digest(journal) == after_append
    summary = {"core_tree":TREE,"fixture_pins":PINS,"synthetic_turns":28,"page_limit":50,
               "original_rows":len(first),"updated_rows":len(latest),
               "unknown_revision_http":400,"old_named_page_preserved":True,"refresh_matches_full":True,"prompt_positions_match":True,
               "cold_projection_identical":True,"journal_unchanged_by_reads":True,
               "external_model_requests":0,"clean_shutdowns":2}
    (root/"result.json").write_text(json.dumps(summary, indent=2)+"\n")
    print(json.dumps(summary, indent=2))

if __name__ == "__main__":
    main()
