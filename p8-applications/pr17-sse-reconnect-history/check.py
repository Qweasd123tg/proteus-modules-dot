"""Reconnect live SSE and fill a gap from the current session snapshot."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import tomllib
import time
from urllib.parse import urlencode

TREE = "df224f14a01ac24aaa480e3d6ebd897963753366"
PINS = {
    "cli": "341f261e522f307781631a4226e1c9896154c01a6f7a071b0382af1fabcf889b",
    "reference": "2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c",
    "storage": "9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06",
    "http_helper": "b0025dd3a71fe56ef8589d644a75bcf619165f80cafcf9edf7e231e7e904e3b2",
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

    def read_until(event_stream, accept, sequential_trace):
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            h["check_disk"](root)
            line = event_stream.readline(1 << 20)
            assert line, "premature SSE EOF"
            if not line.startswith(b"data: "):
                continue
            data = json.loads(line[6:])
            assert data.get("type") == "event", data
            event = data["event"]
            assert event["type"] != "event_stream_lagged", event
            sequential_trace.append(event)
            if accept(event):
                return event
        raise AssertionError("no matching SSE event")

    def find_snapshot(stream, trace):
        return read_until(stream, lambda event: event["type"] == "session_snapshot", trace)["snapshot"]

    def find_turn(stream, trace, request):
        return read_until(stream, lambda event: event["type"] == "execution_updated"
            and (event["execution"].get("last") or {}).get("run_id") == request, trace)["execution"]["last"]

    def new_prompts(trace):
        return [item["text"] for item in trace if item["type"] == "user_message_submitted"]

    with h["instance"](root, v.cli.resolve(strict=True), "writer", profile) as (ask, sub, proc):
        opened = ask("POST", "/new-session", {"id": "fixture"})
        assert opened["ok"], opened
        session = opened["output"]["session_dir"]
        assert Path(session).resolve().is_relative_to(root.resolve())
        journal = Path(session)/"journal.jsonl"
        route = "/events?" + urlencode({"session_dir":session})

        def send(i):
            result = ask("POST", "/request?" + urlencode({"session_dir":session}),
                         {"type":"send","id":f"send-{i:02}","text":f"synthetic row {i:02}"})
            assert result["ok"], result

        for i in range(26):
            send(i)
        initial, initial_tail = projection(ask, session)
        trace1, trace2 = [], []
        with sub(route, raw=True) as original:
            original_snap = find_snapshot(original, trace1)
            assert original_snap["transcript"] == initial_tail["messages"]
            send(26)
            assert find_turn(original, trace1, "send-26")["status"] == "success"
        assert new_prompts(trace1) == ["synthetic row 26"]

        send(27)  # No live subscriber.
        before_reconnect = digest(journal)
        gap_end, gap_tail = projection(ask, session)
        assert len(gap_end) == len(initial) + 4 and gap_end[:len(initial)] == initial
        assert digest(journal) == before_reconnect
        with sub(route, raw=True) as recovered:
            reconnect = find_snapshot(recovered, trace2)
            assert reconnect["stream_id"] == original_snap["stream_id"]
            assert reconnect["seq"] > original_snap["seq"]
            assert reconnect["transcript"] == gap_tail["messages"]
            assert reconnect["history"]["revision"] == gap_tail["revision"]
            assert [row["text"] for row in reconnect["transcript"] if row["role"] == "user"][-2:] == [
                "synthetic row 26", "synthetic row 27",
            ]
            assert digest(journal) == before_reconnect, "reconnect changed canonical history"
            send(28)
            assert find_turn(recovered, trace2, "send-28")["status"] == "success"
        assert new_prompts(trace2) == ["synthetic row 28"], trace2
        latest, latest_tail = projection(ask, session)
        assert latest[:len(gap_end)] == gap_end and len(latest) == len(gap_end) + 2
        assert [r["text"] for r in latest if r["role"]=="user"] == [f"synthetic row {i:02}" for i in range(29)]
        after = digest(journal)
        assert proc.poll() is None

    with h["instance"](root, v.cli.resolve(strict=True), "reader", profile) as (ask, _, proc):
        cold, tail = projection(ask, session)
        assert cold == latest and tail == latest_tail and proc.poll() is None
    assert digest(journal) == after

    summary = {"tree":TREE,"fixture_pins":PINS,"initial_rows":len(initial),
        "rows_after_gap":len(gap_end),"rows_after_next_live_turn":len(latest),
        "reconnect_snapshot_matches_paged_history":True,"snapshot_advanced_in_same_live_incarnation":True,
        "already_materialized_prompts_not_replayed_as_sse_deltas":True,
        "cold_projection_identical":True,"reconnect_and_cold_read_unchanged_journal":True,
        "external_model_requests":0}
    print(json.dumps(summary, indent=2))

if __name__ == "__main__":
    main()
