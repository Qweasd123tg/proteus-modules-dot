"""Re-run only the existing strict P6 owner and reconnect scenarios on the exact fence build."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
PREVIOUS_TREE = "76d3b1b11888f8e7226f2fed774b6f40c483e6fb"
TREE = "e670a2191d609b67217d59d967c0edbce3f9876c"
PREVIOUS_PATCH = "d70bc4f2ff4d2b03d2597123605b7e4f4aae511e96ce410cfd357977c579eea0"
PATCH = "decec0e7d053916f264fb42233d727200845c58b41a4038cb654b319213d9e7e"
ELF = "f9a77af47db05e20242a4152e14b7aaadf77ad4daec6625fc18fc3512bae3d49"
SUITE = "75d11d2417f062e7e525fd7f63d5438d7e24f39533ab2e3d8ae15958c782eaa5"
PRIOR = "9eb40ed4a884bf015bae5256f7c6d79f2d08d687d2d2d68071ca3cb41743a8e4"


def h(buf):
    return hashlib.sha256(buf).hexdigest()


def proof_of_exact_changes(text):
    before = text
    edits = ((f'TREE = "{PREVIOUS_TREE}"', f'TREE = "{TREE}"'),
             (f'PATCH = "{PREVIOUS_PATCH}"', f'PATCH = "{PATCH}"'))
    for old, new in edits:
        if text.count(old) != 1 or new in text:
            raise ValueError("unexpected_suite_source_shape")
        text = text.replace(old, new)
    reverse = text
    for old, new in reversed(edits):
        if reverse.count(new) != 1 or old in reverse:
            raise ValueError("literal_edit_not_reversible")
        reverse = reverse.replace(new, old)
    if reverse != before:
        raise ValueError("literal_edit_not_reversible")
    return text, {"before_sha256": h(before.encode()), "after_sha256": h(text.encode()),
                  "exact_provenance_literals_replaced": 2, "reverse_exact": True}


def run(a):
    src, prior = a.suite.read_bytes(), a.prior_run.read_bytes()
    if h(src) != SUITE or h(prior) != PRIOR:
        raise ValueError("wrong_predecessor_source_or_observation")
    code, edits = proof_of_exact_changes(src.decode())
    m = {"__file__": "pinned-p6-suite", "__name__": "pinned_p6_suite"}
    exec(compile(code, m["__file__"], "exec"), m)
    require = m["require"]

    def verify_full_fence_build(args):
        require(sys.flags.optimize == 0, "assertions_must_be_enabled")
        require(args.elf == ELF, "wrong_independent_fence_digest")
        build = json.loads(args.receipt.read_text())
        version = json.loads(args.version.read_text())
        require((version["tree"], version["elf_sha256"], version["rc"]) == (TREE, ELF, 0),
                "wrong_version_receipt")
        require((build["tree"], build["elf_sha256"], build["bytes"]) == (TREE, ELF, args.cli.stat().st_size) and
                not build.get("metadata_only") and build.get("linked", True) is not False, "wrong_native_receipt")
        chain = [(p["result_tree"], p["sha256"]) for p in build["patches"]]
        require(len(chain) >= 3 and chain[-3][0] == m["BASE_TREE"] and
                chain[-2:] == [(PREVIOUS_TREE, PREVIOUS_PATCH), (TREE, PATCH)], "wrong_patch_chain")
        require(all(build[k]["returncode"] == 0 for k in ("lib", "cli")) and
                build["source_blobs_verified_before_after"] == 1079, "incomplete_build")
        with args.cli.open("rb") as f:
            require(f.read(4) == b"\x7fELF", "not_native_elf")
        require(m["sha"](args.cli) == args.elf, "candidate_elf_mismatch")

    # The predecessor check knew a single new patch. Check the real extended receipt instead;
    # don't modify any on-disk or in-memory receipt to conform to the old chain.
    m["build_provenance"] = verify_full_fence_build
    current = m["redact"](lambda: m["run"](a))
    previous = json.loads(prior)
    cmp = None
    if current["result"] == "GREEN":
        cmp = {k: current["owner_shutdown"][k] == previous["owner_shutdown"][k]
               for k in ("checks", "parent_event_log")}
        cmp["same_core_reconnect"] = current["same_core_reconnect"] == previous["same_core_reconnect"]
        require(all(cmp.values()), "unexpected_characterized_parity_difference")
    current["previous_green_receipt_sha256"] = PRIOR
    current["parity"] = cmp
    current["suite_provenance_edit_proof"] = edits
    return current


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("suite", "prior-run", "oracle", "owner-fixture", "reconnect-fixture", "cli",
                 "reference", "storage", "core-source", "scratch", "receipt", "version"):
        p.add_argument("--" + name, required=True, type=Path)
    p.add_argument("--elf", required=True)
    try:
        result = run(p.parse_args())
    except Exception as error:
        result = {"result": "ERROR", "kind": type(error).__name__}
    print(json.dumps(result, indent=2, sort_keys=True))
    sys.exit({"GREEN": 0, "ERROR": 2, "RED": 3}[result["result"]])
