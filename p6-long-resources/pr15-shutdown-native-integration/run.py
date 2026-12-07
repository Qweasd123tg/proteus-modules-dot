"""Exact P6 candidate: owning shutdown and independent same-Core reconnect control."""
import argparse
from contextlib import redirect_stderr, redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import tempfile
from types import SimpleNamespace

sys.dont_write_bytecode = True
BASE_TREE = "df224f14a01ac24aaa480e3d6ebd897963753366"
BASE_ELF = "341f261e522f307781631a4226e1c9896154c01a6f7a071b0382af1fabcf889b"
TREE = "76d3b1b11888f8e7226f2fed774b6f40c483e6fb"
PATCH = "d70bc4f2ff4d2b03d2597123605b7e4f4aae511e96ce410cfd357977c579eea0"
PINS = {
    "oracle": "01548a07b37093c8c7167e16b78e6d52b6d50a343e64602a7dc0ebc4eff615c8",
    "reconnect": "5f354cce001a7c8b26a033e86f78c8b77b93c98c4e1ff54015596bacdb6eb15d",
    "peer": "ec4bcbe7201f81845c4baa35f1c05a52bf5d44153bd32f937384b1242696d4c9",
}
CORE_RECONNECT_SUCCESS = (
    "same_core_pid", "same_session_uuid_on_reconnect", "independent_http_and_sse_clients",
    "distinct_session_uuids", "distinct_live_child_workers", "owner_workflow_on_cancel_observed",
    "other_repeated_wait_empty", "clean_shutdown",
)


class StageFailure(Exception):
    pass


def require(condition, label):
    if not condition:
        raise StageFailure(label)


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def pinned_bytes(p, key):
    data = p.read_bytes()
    require(hashlib.sha256(data).hexdigest() == PINS[key], key + "_source_mismatch")
    return data


def build_provenance(a):
    require(sys.flags.optimize == 0, "assertions_must_be_enabled")
    require(re.fullmatch(r"[a-f0-9]{64}", a.elf) and a.elf != BASE_ELF, "expected_candidate_elf_required")
    build = json.loads(a.receipt.read_text())
    require(build["tree"] == TREE and build["elf_sha256"] == a.elf, "wrong_build_receipt")
    require(not build.get("metadata_only") and build.get("linked", True) is not False, "not_linked")
    patches = build["patches"]
    require((patches[-2]["result_tree"], patches[-1]["result_tree"], patches[-1]["sha256"]) ==
            (BASE_TREE, TREE, PATCH), "wrong_build_patch_chain")
    require(all(build[k]["returncode"] == 0 for k in ("lib", "cli")) and
            build["source_blobs_verified_before_after"] > 0, "incomplete_build")
    with a.cli.open("rb") as f:
        require(f.read(4) == b"\x7fELF", "candidate_is_not_elf")
    require(build["bytes"] == a.cli.stat().st_size and sha(a.cli) == a.elf, "candidate_elf_mismatch")


def reconnect(a, original, worker):
    text = original.decode("utf-8")
    # Only expected provenance changes. The bytes above pin the exact previous operational test.
    for old, new in ((BASE_TREE, TREE), (BASE_ELF, a.elf)):
        old, new = repr(old).replace("'", '"'), repr(new).replace("'", '"')
        require(text.count(old) == 1, "unexpected_provenance_shape")
        text = text.replace(old, new)
    with tempfile.TemporaryDirectory(dir=a.scratch, prefix="reconnect-control-") as tmp:
        root = Path(tmp)
        (root / "held_peer.py").write_bytes(worker)
        stage = {"__file__": str(root / "verify.py"), "__name__": "pinned_reconnect"}
        exec(compile(text, "pinned_reconnect", "exec"), stage)
        observed = stage["verify"](SimpleNamespace(cli=a.cli, core_source=a.core_source, worker=a.storage,
                                                  reference=a.reference, output=root / "unused.json"))
    require((observed["core_tree"], observed["core_sha256"]) == (TREE, a.elf), "reconnect_wrong_provenance")
    for name in CORE_RECONNECT_SUCCESS:
        require(observed[name] is True, "reconnect_failed_" + name)
    for left, right in (("owner_before_disconnect", "owner_after_reconnect_next_turn"),
                        ("owner_before_disconnect", "other_agent_after_owner_interrupt")):
        require(observed[left]["status"] == observed[right]["status"] == "running", "reconnect_lost_running_peer")
    require(observed["owner_first_wait"]["status"] == "cancelled" and
            observed["owner_repeated_interrupt"]["status"] == "already_terminal" and
            observed["owner_terminal_delivery_count_observed_by_wait_agent"] == 1 and
            observed["other_terminal"]["status"] == "completed" and
            observed["core_restart_tested"] is False, "reconnect_wrong_terminal")
    return {"result": "GREEN", **{name: True for name in CORE_RECONNECT_SUCCESS},
            "owner_terminal_deliveries": 1, "b_terminal": "completed", "restart_tested": False}


def redact(function):
    try:
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            return function()
    except StageFailure as error:
        return {"result": "ERROR", "kind": str(error)}
    except Exception as error:
        return {"result": "ERROR", "kind": type(error).__name__}


def run(a):
    build_provenance(a)
    oracle_bytes = pinned_bytes(a.oracle, "oracle")
    original = pinned_bytes(a.reconnect_fixture / "verify.py", "reconnect")
    worker = pinned_bytes(a.reconnect_fixture / "held_peer.py", "peer")
    module = {"__file__": str(a.oracle), "__name__": "pinned_owner_oracle"}
    exec(compile(oracle_bytes, "pinned_owner_oracle", "exec"), module)

    def owner_shutdown():
        data, rc = module["gate"](SimpleNamespace(
            cli=a.cli, core_source=a.core_source, storage=a.storage, reference=a.reference, fixture=a.owner_fixture,
            scratch=a.scratch, receipt=a.receipt, tree=TREE, elf=a.elf, action="owner-shutdown"))
        require(rc in (0, 3), "owner_invalid_gate_status")
        return data

    results = {
        "owner_shutdown": redact(owner_shutdown),
        "same_core_reconnect": redact(lambda: reconnect(a, original, worker)),
    }
    require(sha(a.cli) == a.elf, "candidate_changed_during_test")
    statuses = {r["result"] for r in results.values()}
    status = "ERROR" if "ERROR" in statuses else ("RED" if "RED" in statuses else "GREEN")
    return {"tree": TREE, "elf_sha256": a.elf, **results, "result": status}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("oracle", "owner-fixture", "reconnect-fixture", "cli", "reference",
                "storage", "core-source", "scratch", "receipt"):
        p.add_argument("--" + arg, type=Path, required=True)
    p.add_argument("--elf", help="verified candidate binary digest, independent of the receipt", required=True)
    a = p.parse_args()
    result = redact(lambda: run(a))
    print(json.dumps(result, sort_keys=True, indent=2))
    sys.exit({"GREEN": 0, "ERROR": 2, "RED": 3}[result["result"]])
