"""Synthetic P4 gate: exact archive pin and relocated PR10d objects, no runtime."""
import argparse
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess

VERIFIER = "04ddd68dbf9f8c43649749bc32526339e92dd9ba553418979e6e7c9fc97f198f"
FIXTURE = "850ec8e9ead1a9f6af042d8b427d18e7ea57d355b884c692a454253c46a73170"
WORKER = "0e7f508f3695a9c76d10da707ffa7d3520aa563910214ec09d8fbe4fae029686"
CURRENT = "65e026af82b2281370223745ad5c8f35f71344c0bc35d2d00b35809c81f45d8a"
HISTORICAL = "06e51fc3fa9b16fc1f27dc1dac2b917f4b915f2ed567b6c206b0932cbbfeaebc"
DESCRIPTORS = {CURRENT: (40513, "image/png"), HISTORICAL: (72, "image/png")}
ROOT = "/inputs/objects"


def sha(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def tree(path):
    return {str(p.relative_to(path)): sha(p) for p in path.rglob("*") if p.is_file()}


def run(command):
    return subprocess.run(command, capture_output=True, text=True, timeout=25)


def success(command):
    p = run(command)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


def rejected(command, diagnostic):
    p = run(command)
    assert p.returncode > 0 and not p.stdout and diagnostic in p.stderr, (p.returncode, p.stdout, p.stderr)
    return p.returncode


def descriptors(items):
    values = {i["sha256"]: (i["bytes"], i["mime_type"]) for i in items}
    assert len(values) == len(items)
    return values


def canonical_history(messages):
    # The donor's independent synthetic oracle uses exactly compact UTF-8
    # typed message order; this is not a claim about Python f64 vs Rust JSON.
    packed = b"".join(
        hashlib.sha256(json.dumps(m, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).digest()
        for m in messages
    )
    return hashlib.sha256(packed).hexdigest()


def main():
    p = argparse.ArgumentParser()
    for name in ("run", "candidate", "archive", "verifier", "fixture", "worker"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--candidate-sha256", required=True)
    p.add_argument("--prepare-only", action="store_true")
    a = p.parse_args()
    for name in ("run", "candidate", "archive", "verifier", "fixture", "worker"):
        path = getattr(a, name)
        assert path.is_absolute() and path == path.resolve(), name
    assert not a.run.exists() and not a.run.is_relative_to(a.archive) and not a.archive.is_relative_to(a.run)
    for path, expected in ((a.candidate, a.candidate_sha256), (a.verifier, VERIFIER), (a.fixture, FIXTURE), (a.worker, WORKER)):
        assert sha(path) == expected, path.name
    spec = importlib.util.spec_from_file_location("legacy_fixture_verifier", a.verifier)
    verifier = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(verifier)
    a.run.mkdir(mode=0o700)
    out = a.run / "output"
    out.mkdir(mode=0o700)
    envroot = a.run / "env"
    envroot.mkdir(mode=0o700)
    dirs = {}
    for key in ("HOME", "TMPDIR", "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_STATE_HOME", "XDG_DATA_HOME"):
        dirs[key] = envroot / key.lower()
        dirs[key].mkdir(mode=0o700)
    env = ["PATH=/usr/bin", *(f"{k}={v}" for k, v in dirs.items())]
    ns = ["bwrap", "--die-with-parent", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc"]
    setup = success(ns + [
        "--bind", str(a.run), str(a.run), "--chdir", str(a.run), "--clearenv",
        "--", "/usr/bin/python3", "-B", str(a.fixture), "--verifier", str(a.verifier),
        "--archive", str(a.archive), "--case", str(a.run / "inputs"), "--historical", "intact",
    ])
    assert setup["historical_sha256"] == HISTORICAL and setup["current_sha256"] == CURRENT
    pairs = {}
    for b in ("jsonl", "sqlite"):
        slot = verifier.shape(a.archive, b)[0]
        original = a.archive / f"http-{b}" / slot
        donor = a.run / "inputs" / f"http-{b}" / slot
        protected = (*verifier.paths(donor, b)[:3], donor / "images")
        old_sessions = a.archive / f"http-{b}" / "sessions"
        before = {p: sha(p) for p in (*verifier.paths(donor, b)[:3], *verifier.paths(original, b)[:3],
                                     donor / "images" / CURRENT, donor / "images" / HISTORICAL,
                                     original / "images" / CURRENT)}
        old_rows = verifier.journal(donor, b)
        stage = ns + [
            "--bind", str(out), str(out), "--bind", str(envroot), str(envroot), "--bind", str(donor.parent), str(donor.parent),
            *(x for p in protected for x in ("--ro-bind", str(p), str(p))),
            "--tmpfs", str(old_sessions), "--chdir", str(out), "--clearenv", "--", "/usr/bin/env", *env,
            "/bin/sh", "-ec", 'test ! -e "$1"; test ! -e "$2"; shift 2; exec "$@"', "masked-source",
            str(original), str(original / "images" / CURRENT), str(a.candidate), b, str(a.worker), str(donor),
        ]
        archive = out / f"{b}-compatibility.json"
        fresh_bundle = out / f"{b}-bundle"
        moved = out / f"{b}-moved-bundle"
        source = success(stage + ["--stage-compatibility-archive", str(archive)])
        bundle_report = success(stage + ["--stage-image-bundle", str(fresh_bundle)])
        assert source["typed_records_sha256"] == bundle_report["typed_records_sha256"]
        raw_archive = sha(archive)
        rejected(stage + ["--stage-compatibility-archive", str(archive)], "File exists")
        assert sha(archive) == raw_archive
        fresh_bundle.rename(moved)
        visible = [d for _, kind, d, _ in old_rows if kind == "history_mutated"][-1]["messages"]
        assert canonical_history(visible) == source["ordered_history_sha256"]
        rebound = deepcopy(visible)
        changed = 0
        for message in rebound:
            for part in message["parts"]:
                item = part["payload"].get("Image")
                if item:
                    assert item["image"]["id"] == CURRENT
                    item["image"]["path"] = f"{ROOT}/{CURRENT}"
                    changed += 1
        assert changed == 1, "expected one visible and one historically referenced image"
        pairs[b] = (archive, raw_archive, moved, tree(moved), source, canonical_history(rebound), original, donor, before)

    if a.prepare_only:
        prepared = [{"backend": b, "archive_sha256": case[1], "prepared_only": True}
                    for b, case in pairs.items()]
        (a.run / "prepared.json").write_text(json.dumps(prepared, indent=2) + "\n")
        print(json.dumps(prepared))
        return

    receipts = []
    for b, (archive, pin, moved, inventory, source, rebound_sha, original, donor, before) in pairs.items():
        other = pairs["sqlite" if b == "jsonl" else "jsonl"][2]
        branch = [
            "bwrap", "--die-with-parent", "--ro-bind", "/usr", "/usr",
            "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64",
            "--symlink", "usr/bin", "/bin", "--dev", "/dev", "--tmpfs", "/tmp",
            "--dir", "/inputs", "--ro-bind", str(a.candidate), "/reader",
            "--ro-bind", str(archive), "/inputs/archived.json",
        ]
        execute = [
            "--chdir", "/", "--clearenv", "--", "/bin/sh", "-ec",
            'test ! -e "$1"; test ! -e "$2"; test ! -e "$3"; test ! -e "$4"; shift 4; exec /reader "$@"',
            "isolated-cold", str(original), str(donor), str(a.worker), str(a.archive / f"http-{b}" / "project"),
        ]
        def command(bundle, *args):
            return branch + ["--ro-bind", str(bundle), ROOT] + execute + list(args)
        def compatibility(bundle, expected=pin):
            return command(bundle, "read-compatibility-attachments", "/inputs/archived.json", expected, ROOT)
        report = success(compatibility(moved))
        old_reader = success(command(moved, "read-image-bundle", ROOT))
        assert report["archive_sha256"] == pin
        assert report["typed_records_sha256"] == source["typed_records_sha256"]
        assert report["ordered_history_sha256"] == source["ordered_history_sha256"] == old_reader["ordered_history_sha256"]
        assert report["resolved_history_sha256"] == rebound_sha == old_reader["resolved_history_sha256"]
        assert report["source_last_seq"] == 16 and report["history_revision"] == 4 and report["history_messages"] == 4
        assert report["complete_session"] is False
        assert descriptors(report["verified_images"]) == DESCRIPTORS
        assert [item["path"] for item in report["resolved_images"]] == [f"{ROOT}/{CURRENT}"]
        cases = {
            "wrong_pin": rejected(compatibility(moved, "f" * 64), "externally pinned bytes"),
            "wrong_donor": rejected(compatibility(other), "different source boundary"),
        }
        for name, key in (("current", CURRENT), ("historical", HISTORICAL)):
            for mutation in ("missing", "corrupt"):
                altered = out / f"{b}-{name}-{mutation}"
                shutil.copytree(moved, altered)
                obj = altered / key
                if mutation == "missing":
                    obj.unlink()
                    marker = "No such file"
                else:
                    data = bytearray(obj.read_bytes())
                    data[-1] ^= 1
                    obj.write_bytes(data)
                    marker = "length, digest or MIME mismatch"
                cases[f"{name}_{mutation}"] = rejected(compatibility(altered), marker)
        stripped = out / f"{b}-missing-object-and-index"
        shutil.copytree(moved, stripped)
        (stripped / HISTORICAL).unlink()
        index = stripped / "bundle.json"
        body = json.loads(index.read_bytes())
        body["images"] = [item for item in body["images"] if item["sha256"] != HISTORICAL]
        index.write_text(json.dumps(body))
        cases["historical_file_and_index_removed"] = rejected(compatibility(stripped), "inventories differ")
        assert tree(moved) == inventory and sha(archive) == pin
        assert all(sha(p) == h for p, h in before.items())
        receipts.append({
            "backend": b, "candidate_sha256": a.candidate_sha256, "pinned_archive_sha256": pin,
            "physical_rows": report["source_last_seq"], "history_revision": report["history_revision"],
            "history_messages": report["history_messages"], "verified_image_count": len(report["verified_images"]),
            "resolved_visible_images": len(report["resolved_images"]), "old_namespace_absent": True,
            "original_and_copied_inputs_unchanged": True, "archived_source_unchanged": True,
            "agrees_with_pr10d_reader": True, "independent_path_resolution_oracle": True,
            "rejected": cases, "complete_session": False,
        })
    (a.run / "receipt.json").write_text(json.dumps(receipts, indent=2) + "\n")
    print(json.dumps(receipts))


if __name__ == "__main__":
    main()
