"""Acceptance of the explicit installed continuation on isolated synthetic data."""
import argparse
import contextlib
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import tempfile
import time
from urllib.parse import urlencode
from uuid import UUID

W = Path(__file__).resolve().parent.parent
E66 = W / "pr11e2e66-native/read-confirmed-only.py"
E66_SHA = "a01f2950490b1602ad40a3b74447d2bd95d5cd2685ee0adb004b06cfa342c095"
WRITER_FEATURE = "private-pinned-installed-writer"
BAD_FEATURES = {
    "private-installed-e2d56", "private-installed-fixture", "private-installed-pilot",
    "local-aggregate-lab",
}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def load():
    with E66.open("rb") as file:
        require(hashlib.file_digest(file, "sha256").hexdigest() == E66_SHA,
                "the exact E2d66 helper changed")
    spec = importlib.util.spec_from_file_location("e66", E66)
    e66 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(e66)
    return e66, *e66.helpers()


def build_inputs(e66, e63, a):
    declared = set(a.core_feature)
    require(WRITER_FEATURE in declared and not declared & BAD_FEATURES,
            "expected independently declared nonfixture writer features")
    core = e66.read_receipt(a.core_receipt, a.core_tree, "proteus", declared)
    worker = e66.read_receipt(a.worker_receipt, a.worker_tree, e63.WORKER, e66.WORKER_FEATURES)
    inputs = core["manufacturing_inputs"]
    require(inputs["worker_input_sha256"] == e66.sha(a.worker_pin)
            and inputs["writer_descriptor_input_sha256"] == e66.sha(a.writer_descriptor),
            "candidate did not compile the expected worker and independent writer descriptor")
    require(json.loads(a.worker_pin.read_text()) == {
        "role": e63.WORKER, "bytes": worker["bytes"], "sha256": worker["sha256"],
    }, "worker pin does not match the exact candidate receipt")
    descriptor = json.loads(a.writer_descriptor.read_text())
    require(set(descriptor) == {"component_id", "component"}
            and descriptor["component_id"] == "e2d56-storage",
            "writer descriptor is not the reference test profile's exact component")
    return core, worker, descriptor


def snapshot_neighbor(up, slot, backend):
    files = (
        slot / "session.json",
        slot / ("journal.jsonl" if backend == "jsonl" else "journal.sqlite"),
        slot.with_name(f".{slot.name}.storage-control.json"),
    )
    require(files[0].is_file() and files[1].is_file(),
            "ordinary sibling is missing its real journal")
    return {p: (up.sha(p) if p.is_file() else None) for p in files}


def prepare_neighbor(e66, up, release, lane):
    work, cfg, env, selected_slot, selected_id = lane["group"]
    baseline = {row.parent for row in (cfg.parent / "sessions").rglob("session.json")}
    require(baseline == {selected_slot}, "fresh donor must have only one prepared selected chat")
    isolated = {k: v for k, v in env.items() if not k.startswith("PROTEUS_")}
    isolated["PATH"] = f"{release}/bin:/usr/bin:/bin"
    with up.h.session(release / "proteus", cfg, work, isolated, release, None) as (rpc, child):
        require(rpc("history_summary")["messages"] == 0, "sibling is not an ordinary new chat")
        rpc("send", text=f"{lane['backend']}-ordinary-neighbor")
        require(rpc("history_summary")["messages"] == 2, "missing distinct sibling transcript")
        workers = up.h.pair(child, release)
    up.d.reap_descendants()
    up.r.reaped(child.pid, *workers)
    (neighbor,) = {row.parent for row in (cfg.parent / "sessions").rglob("session.json")} - baseline
    meta = json.loads((neighbor / "session.json").read_text())
    sid = meta["session_id"]
    require(neighbor.parent == selected_slot.parent and neighbor.resolve(strict=True) == neighbor
            and str(UUID(sid)) == sid and sid != selected_id
            and meta["workspace_path"] == str(work),
            "synthetic neighbor is not a distinct ordinary sibling")
    graph = snapshot_neighbor(up, neighbor, lane["backend"])
    control = next(p for p in graph if p.name.endswith(".storage-control.json"))
    require(not control.exists() or json.loads(control.read_text()).get("ownership") is None,
            "ordinary sibling already has a transferred owner")
    lane["catalog"] = up.prior.sha_catalog(cfg)
    lane["files"][lane["leaf"] / "custody/prepared-selection-v1.json"] = e66.sha(
        lane["leaf"] / "custody/prepared-selection-v1.json")
    lane["neighbor"] = neighbor, sid, graph


def command(release, group, *, saved=None, expected=None, http=True):
    work, cfg, env, slot, sid = group
    isolated = {k: v for k, v in env.items() if not k.startswith("PROTEUS_")}
    isolated["PATH"] = f"{release}/bin:/usr/bin:/bin"
    token = secrets.token_hex(32)
    args = [
        str(release / "proteus"), "--config", str(cfg), "--cwd", str(work),
        "--resume-session", str(saved if saved is not None else slot),
        "--expect-session-id", expected if expected is not None else sid,
        "--continue-confirmed-text", "server",
    ]
    if http:
        args += ["http", "--host", "127.0.0.1", "--port", "0", "--token", token, "--ready-stdout"]
    else:
        args.append("stdio")
    return args, isolated, token


@contextlib.contextmanager
def listener(up, release, group):
    argv, env, token = command(release, group)
    work = group[0]
    s = up.s
    workers = set()
    with tempfile.TemporaryFile(dir=work) as out, tempfile.TemporaryFile(dir=work) as err:
        child = subprocess.Popen(argv, cwd=work, env=env, stdin=subprocess.DEVNULL,
                                 stdout=out, stderr=err, start_new_session=True)
        try:
            until = time.monotonic() + 20
            while (port := s["ready_port"](s["capture"](out))) is None:
                require(child.poll() is None and time.monotonic() < until,
                        "continuation not ready: " + s["capture"](err)[-1500:].replace(
                            token, "<token>").replace(str(work.parent.parent), "<synthetic-root>"))
                time.sleep(0.02)
            workers = up.h.pair(child, release)
            require(len(workers) == 1, "expected one live worker in the selected release")
            yield port, token, child, workers
            require(up.h.pair(child, release) == workers,
                    "selected storage peer changed during an accepted turn")
        finally:
            # This private listener has no /shutdown route in the current
            # contract. Stop the settled Core and require its actual worker
            # to exit; this is not an assertion about graceful shutdown.
            s["reap_on_error"](child)
            up.d.reap_descendants()
            up.r.reaped(child.pid, *workers)


def cold_control(up, release, lane, label, *, saved=None, expected=None, http=True, diagnostic=None):
    argv, env, token = command(release, lane["group"], saved=saved, expected=expected, http=http)
    result = up.s["probe"](label, argv, lane["group"][0], env)
    up.d.reap_descendants()
    require(result["exit"] > 0 and not result["stdout"].strip() and result["stderr"].strip()
            and (diagnostic is None or diagnostic in result["stderr"]),
            f"{label}: explicit continuation did not fail closed before readiness: "
            + result["stderr"][-1200:].replace(token, "<token>"))


def durable(e63, up, lane, seq):
    return e63.durable(up, lane["control"], lane["receiver"], lane["group"][-1], seq)


def check_stock(e65, up, lane, selected_snapshot=None):
    # Only the selected transfer Control is expected to advance. All old
    # donor bytes, catalog and independent custody are still seed-relative.
    selected_snapshot = lane["snapshot"] if selected_snapshot is None else selected_snapshot
    e65.unchanged_stock(up, dict(lane, snapshot=selected_snapshot))
    require(up.sha(lane["publication"]) == lane["publication_sha"],
            "installed custody publication changed")
    neighbor, sid, baseline = lane["neighbor"]
    require(snapshot_neighbor(up, neighbor, lane["backend"]) == baseline
            and json.loads((neighbor / "session.json").read_text())["session_id"] == sid,
            "unrelated ordinary sibling was changed, reassigned, or enrolled")


def check_view(e65, lane, port, token, expected, snapshot):
    _, _, _, slot, sid = lane["group"]
    query = "?" + urlencode({"session_dir": str(slot)})
    view = e65.request(port, token, "/conversation" + query)
    revision = snapshot[0]["current"]["history_revision"]
    require(view["source"]["session_id"] == sid and view["source"]["revision"] == revision
            and view["conversation"]["messages"] == expected,
            "conversation lost the exact UUID, durable revision, or full transcript")
    rows = e65.request(port, token, "/history" + query)
    require(len(rows) == len(expected), "history omitted or duplicated confirmed rows")
    for row, message in zip(rows, expected, strict=True):
        text = "".join(
            part.get("payload", {}).get("Text", {}).get("text", "") for part in message["parts"])
        require(row["message_id"] == message["id"] and row["role"] == message["role"].lower()
                and row["streaming"] is False and row["text"] == text,
                "settled history disagrees with confirmed conversation row")


def check_bad_bearer(e65, e63, up, lane, port, token, expected, snapshot):
    wrong = ("1" if token.startswith("0") else "0") + token[1:]
    slot = lane["group"][3]
    response = e65.request(port, wrong, "/send", dict(
        id="unauthorized-control", text="this synthetic request must not run",
        session_dir=str(slot)), status=401)
    require(response == {"ok": False, "error": "missing or invalid app-server session token"},
            "invalid bearer was not stopped at the HTTP authentication gate")
    seq = snapshot[0]["current"]["session_seq"]
    require(durable(e63, up, lane, seq) == snapshot,
            "invalid bearer changed the independent receiver rows or Control")
    check_stock(e65, up, lane, snapshot)
    check_view(e65, lane, port, token, expected, snapshot)


def successor(up, e65, e63, lane, port, token, before, snapshot, suffix):
    _, _, _, slot, sid = lane["group"]
    text = f"{lane['backend']}-installed-{suffix}"
    reply = e65.request(port, token, "/send", dict(id=text, text=text, session_dir=str(slot)))
    require(reply.get("id") == text and reply.get("ok") is True,
            "exact authenticated text continuation refused: " + str(reply.get("error"))[:420])
    after = e65.read_history(port, token, slot, sid)
    up.prior.canned_append(before, after, text)
    prior = snapshot[0]["current"]
    new = durable(e63, up, lane, prior["session_seq"] + 1)
    require(new[0]["predecessor"] == prior and new[1] == snapshot[1]
            and new[2][:-1] == snapshot[2] and new[3][:-1] == snapshot[3]
            and new[4][:len(snapshot[4])] == snapshot[4],
            "confirmed receiver did not preserve prior terminal/open/fact rows")
    return after, new


def case(e65, e63, up, release, lane):
    _, _, _, slot, sid = lane["group"]
    route = "/conversation?" + urlencode({"session_dir": str(slot)})
    neighbor, neighbor_sid, _ = lane["neighbor"]
    snapshot = lane["snapshot"]
    seq = snapshot[0]["current"]["session_seq"]
    check_stock(e65, up, lane)
    require(len(lane["visible"]) == 6 and seq == 2, "unknown independent V3 seed")
    # Reject two genuine, existing coordinates paired with the wrong occupant.
    cold_control(up, release, lane, "foreign expected UUID", expected=neighbor_sid)
    cold_control(up, release, lane, "foreign ordinary alias", saved=neighbor, expected=sid)
    cold_control(up, release, lane, "non-HTTP explicit writer", http=False,
                 diagnostic="--expect-session-id is only valid with server http")
    cold_control(up, release, lane, "nil expected UUID", expected=str(UUID(int=0)),
                 diagnostic="--expect-session-id cannot be nil")
    check_stock(e65, up, lane)
    require(durable(e63, up, lane, seq) == snapshot, "invalid selection changed the receiver")
    with listener(up, release, lane["group"]) as (port, token, _, _):
        e65.request(port, None, route, status=401)
        check_bad_bearer(e65, e63, up, lane, port, token, lane["visible"], snapshot)
        after, first = successor(up, e65, e63, lane, port, token, lane["visible"], snapshot, "first")
        check_view(e65, lane, port, token, after, first)
    check_stock(e65, up, lane, first)
    require(durable(e63, up, lane, seq + 1) == first,
            "confirmed turn did not survive both writer processes exiting")
    with listener(up, release, lane["group"]) as (port, token, _, _):
        check_bad_bearer(e65, e63, up, lane, port, token, after, first)
    check_stock(e65, up, lane, first)
    require(durable(e63, up, lane, seq + 1) == first, "cold startup changed committed data")
    return {
        "backend": lane["backend"], "messages": [len(lane["visible"]), len(after), len(after)],
        "initial_revision": snapshot[0]["current"], "final_revision": first[0]["current"],
        "terminal_sha256": first[0]["record_sha256"],
        "real_post_send": True, "cold_same_exact_writer_route": True,
        "both_invalid_starts_refused": True, "independent_ordinary_neighbor_unchanged": True,
        "non_http_and_nil_starts_refused": True, "invalid_bearer_send_unchanged": True,
        "stock_donor_and_custody_unchanged": True,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--disposable-native-continuation", action="store_true", required=True)
    p.add_argument("--core-feature", action="append", required=True,
                   help="independently expected resolved Core package features; repeat")
    p.add_argument("--worker-pin", type=Path, required=True)
    p.add_argument("--writer-descriptor", type=Path, required=True)
    for kind in ("core", "worker"):
        p.add_argument(f"--{kind}-tree", required=True)
        p.add_argument(f"--{kind}-receipt", type=Path, required=True)
        p.add_argument(f"--{kind}-archive", type=Path)
    a = p.parse_args()
    e66, e65, e63, up = load()
    core, worker, descriptor = build_inputs(e66, e63, a)
    seed = []
    for lane, binary, tree, digest in e66.SEED_BUILDS:
        receipt = e66.SEED / (lane + ".json")
        require(e66.sha(receipt) == digest, "synthetic seeding receipt changed")
        seed.append(e63.build(up, receipt, binary, tree))
    reference = up.h.pinned(W, *up.h.REFERENCE)
    result = []
    mask = os.umask(0o077)
    try:
        require(shutil.disk_usage("/tmp").free > e63.FLOOR + (32 << 20)
                + max(sum(r["bytes"] for r in seed), core["bytes"] + worker["bytes"]),
                "insufficient space above the 2 GiB floor")
        with e66.isolated_root() as root:
            home = root / "runtime"
            (home / "state/session-cutover-v1").mkdir(parents=True)
            archives = [e66.SEED / (lane + ".elf.zst") for lane, *_ in e66.SEED_BUILDS]
            old = e66.install_pair(e63, up, home, "20261207T100000Z-1", seed, archives)
            lanes = []
            for name in ("jsonl", "sqlite"):
                lane = e65.prepare_history(e63, up, root, old, name, reference)
                profile = json.loads(lane["group"][1].read_text())
                require(profile["components"][descriptor["component_id"]] == descriptor["component"],
                        "writer descriptor differs from the configured profile; no fallback")
                lane["publication"] = lane["leaf"] / "custody/prepared-selection-v1.json"
                require(lane["publication"].is_file(), "missing installed custody publication")
                lane["publication_sha"] = up.sha(lane["publication"])
                prepare_neighbor(e66, up, old, lane)
                lanes.append(lane)
            custody = {x["leaf"].name for x in lanes}
            require(len(custody) == 2, "donors did not have distinct installed custody")
            up.d.reap_descendants()
            shutil.rmtree(old)  # only our private synthetic release copy, after process exit
            require(shutil.disk_usage("/tmp").free > e63.FLOOR + (16 << 20)
                    + core["bytes"] + worker["bytes"], "insufficient space after seeding")
            release = e66.install_pair(
                e63, up, home, "20261207T100100Z-2", (core, worker), (a.core_archive, a.worker_archive))
            for lane in lanes:
                lane["custody_entries"] = custody
                result.append(case(e65, e63, up, release, lane))
    finally:
        os.umask(mask)
    print(json.dumps({
        "results": result, "core_tree": core["tree"], "core_sha256": core["sha256"],
        "worker_tree": worker["tree"], "worker_sha256": worker["sha256"],
        "seeded_synthetically": True, "continuation_fixture_features": False,
        "configured_shipping_sandbox_verified": False, "graceful_shutdown_verified": False,
    }, sort_keys=True))


if __name__ == "__main__":
    main()
