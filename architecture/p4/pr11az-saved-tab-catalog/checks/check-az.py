#!/usr/bin/env python3
"""Positive AZ witness using prebuilt, independently pinned native Modules/Core libtests.
No build, network provider or production profile. The child HTTP test uses loopback.
"""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import stat
import subprocess
import tempfile
import time

HERE = Path(__file__).resolve().parent
FLOOR = 2 * 1024**3
FILES = {"prepared-bundle.json", "resume-base.sqlite", "ordered-audit.sqlite"}
PREFIX = "service::handoff::audit::tests::"
PRODUCER = PREFIX + "prepared_image_bundle_cold_process_producer"
AV_READER = PREFIX + "prepared_bundle_cold_process_reader"
CORE_PREFIX = "app_server::http::tests::migrated_text::selected_image::"
CORE_READER = CORE_PREFIX + "selected_http_serves_verified_prepared_bundle_image"
AZ_READER = CORE_PREFIX + "selected_http_restores_prepared_saved_tab"
AW_CONTROL = CORE_PREFIX + "selected_http_serves_captured_png_without_legacy_path"
IMAGE_ID = "b1ff9c8ea3a780bad09b346c423d2d0e46815926879b18e841d928376a946640"
OK = re.compile(r"^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; [0-9]+ filtered out; finished in [^\n]+$", re.M)


def must(ok, msg):
    if not ok:
        raise RuntimeError(msg)


def sha(path):
    with path.open("rb") as fp:
        return hashlib.file_digest(fp, "sha256").hexdigest()


def read_json(path):
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def pinned(path, pin):
    path = path.resolve(strict=True)
    must(re.fullmatch(r"[0-9a-f]{64}", pin) and path.is_file() and os.access(path, os.X_OK),
         "expected executable file and a full lowercase SHA-256")
    must(sha(path) == pin, "native executable does not match its independent pin")
    with path.open("rb") as f:
        must(f.read(4) == b"\x7fELF", "expected native ELF, not a script")
    return path


def disk():
    must(all(shutil.disk_usage(x).free > FLOOR for x in (HERE, "/tmp")), "2 GiB floor")


def isolated(base, label):
    root = base / label
    root.mkdir(0o700)
    for name in ("home", "tmp"):
        (root / name).mkdir(0o700)
    return root, {"HOME": str(root / "home"), "TMPDIR": str(root / "tmp"), "PATH": "/usr/bin:/bin"}


def run(exe, name, ignored, root, env):
    disk()
    listing = subprocess.run([exe, "--list", "--exact", name], cwd=root, env=env, check=True,
                             capture_output=True, text=True, timeout=30)
    must(listing.stdout.splitlines().count(name + ": test") == 1, "exact libtest case absent: " + name)
    args = [exe, "--exact", name, "--test-threads=1", "--nocapture"]
    if ignored:
        args.append("--ignored")
    log = root / "libtest.log"
    start = time.monotonic()
    with log.open("x") as stream:
        proc = subprocess.Popen(args, cwd=root, env=env, stdout=stream, stderr=subprocess.STDOUT,
                                start_new_session=True)
        try:
            rc = proc.wait(timeout=60)
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGTERM)
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait()
    output = log.read_text()
    must(rc == 0 and len(OK.findall(output)) == 1 and output.splitlines().count("running 1 test") == 1,
         f"exact native case failed ({rc}): {name}; private diagnostic: {log}")
    disk()
    return output, proc.pid, {"test": name, "passed": True, "seconds": round(time.monotonic() - start, 3)}


def inventory(base):
    entries = list(base.iterdir())
    must({x.name for x in entries} == FILES and all(stat.S_ISREG(x.lstat().st_mode) for x in entries),
         "prepared directory must contain exactly the three regular sealed files")
    return {x.name: sha(x) for x in sorted(entries)}


def independent_oracle(base, oracle_file, producer_tmp):
    receipt = read_json(base / "prepared-bundle.json")
    oracle = read_json(oracle_file)
    history = oracle["resume"]["conversation"]
    seq = [x["session_seq"] for x in oracle["records"]]
    must(history["revision"] == receipt["source_revision"] == {"session_seq": 7, "history_revision": 1}
         and seq == list(range(1, 8)), "unexpected synthetic history cutoff or exact audit sequence")
    (message,) = history["messages"]
    part, = message["parts"]
    must(message["role"] == "User" and part["scope"] == "conversation", "expected one conversation image")
    image = part["payload"]["Image"]["image"]
    must(image["id"] == IMAGE_ID and image["mime_type"] == "image/png", "unexpected stock image")
    path = Path(image["path"])
    must(path.is_absolute() and path == path.resolve() and path.is_relative_to(producer_tmp),
         "image locator is not in the isolated synthetic producer dir")
    must(not path.exists(), "source image is still present")
    stock = oracle["stock_address"]
    old_slot = Path(stock["session_dir"])
    workspace = Path(stock["workspace_path"])
    key = json.loads(receipt["session"]["key"])
    must(key["path"] == str(old_slot) and key["workspace"] == str(workspace),
         "receipt differs from independently observed stock address")
    turn = oracle["records"][0]["entry"]
    must(turn["kind"] == "turn_opened" and turn["payload"]["task"]["cwd"] == str(workspace),
         "the stock journal does not identify the same workspace")
    must(workspace.parent == producer_tmp and workspace.is_dir()
         and workspace.resolve() == workspace and not tuple(workspace.iterdir())
         and old_slot.is_relative_to(producer_tmp) and old_slot != workspace
         and old_slot.parent.parent.name == "sessions" and not old_slot.exists()
         and path.parent.parent == old_slot,
         "old slot or preserved synthetic workspace has an unexpected identity")
    return {"source_revision": receipt["source_revision"], "stock_records": len(seq),
            "stock_conversation_messages": 1, "stock_image_sha256": IMAGE_ID,
            "stock_image_original_path_absent": True,
            "stock_address_independently_matched": True}


def main():
    pa = argparse.ArgumentParser(description=__doc__)
    for component in ("modules", "core"):
        pa.add_argument(f"--{component}-elf", type=Path, required=True)
        pa.add_argument(f"--{component}-sha256", required=True)
    args = pa.parse_args()
    os.umask(0o077)
    disk()
    modules = pinned(args.modules_elf, args.modules_sha256)
    core = pinned(args.core_elf, args.core_sha256)
    must(args.modules_sha256 != args.core_sha256, "expected independent Modules/Core libtest binaries")
    with (HERE.parent / "native.lock").open("ab") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        base = Path(tempfile.mkdtemp(prefix="run-", dir=HERE))
        print("private run directory:", base, flush=True)
        variants, tests = {}, []
        for backend in ("jsonl", "sqlite"):
            lane = base / backend
            lane.mkdir(0o700)
            dest, control = lane / "prepared", lane / "control"
            dest.mkdir(0o700)
            control.mkdir(0o700)
            oracle = control / "stock.json"
            producer, pe = isolated(lane, "producer")
            pe.update(PROTEUS_AV_BACKEND=backend, PROTEUS_AV_DEST=str(dest),
                      PROTEUS_AV_ORACLE=str(oracle), PROTEUS_AZ_KEEP_SYNTHETIC_WORKSPACE="1")
            out, a, first = run(modules, PRODUCER, True, producer, pe)
            pins = re.findall(r"^AV_PREPARED_SHA256=([0-9a-f]{64})$", out, re.M)
            must(len(pins) == 1, "producer must return exactly one independent digest to controller")
            pin = pins[0]
            before = inventory(dest)
            must(before["prepared-bundle.json"] == pin, "written receipt and independently returned pin differ")
            must(stat.S_ISREG(oracle.lstat().st_mode), "stock comparator must be a regular file")
            oracle_pin = sha(oracle)
            details = independent_oracle(dest, oracle, producer / "tmp")
            print(backend + ": real producer + independently pinned receipt ready", flush=True)
            def verify_unchanged():
                must(before == inventory(dest) and oracle_pin == sha(oracle), "sealed input or stock oracle changed")
            ext = dict(PROTEUS_AV_DEST=str(dest), PROTEUS_AV_ORACLE=str(oracle), PROTEUS_AV_SHA256=pin)
            cold, ce = isolated(lane, "storage-check")
            _, b, second = run(modules, AV_READER, True, cold, dict(ce, **ext))
            verify_unchanged()
            read, re_ = isolated(lane, "core-check")
            _, c, third = run(core, CORE_READER, True, read, dict(re_, **ext, PROTEUS_AX_ORACLE_SHA256=oracle_pin))
            verify_unchanged()
            restore, se = isolated(lane, "saved-tab-check")
            _, d, fourth = run(core, AZ_READER, True, restore,
                               dict(se, **ext, PROTEUS_AX_ORACLE_SHA256=oracle_pin))
            verify_unchanged()
            must(independent_oracle(dest, oracle, producer / "tmp") == details,
                 "saved-tab check changed the donor or preserved workspace")
            must(len({a, b, c, d}) == 4, "expected four distinct storage/Core processes")
            variants[backend] = dict(details, independently_prepared_manifest_sha256=pin,
                                     stock_oracle_sha256=oracle_pin, sealed_files_sha256=before,
                                     distinct_processes=True, unchanged_after_each_reader=True)
            tests.extend(dict(test, backend=backend) for test in (first, second, third, fourth))
            print(backend + ": cold Modules and two independent Core loopback checks passed", flush=True)
        work, env = isolated(base, "aw-control")
        _, _, control = run(core, AW_CONTROL, False, work, env)
        tests.append(control)
        must(sha(modules) == args.modules_sha256 and sha(core) == args.core_sha256, "ELF changed during checks")
        report = dict(result="passed", modules_elf_sha256=args.modules_sha256, core_elf_sha256=args.core_sha256,
                      backends=variants, tests=tests, passed=len(tests),
                      scope="Native local synthetic history; selected /resume, /sessions, /history, /image with stock identity. "
                            "No Desktop render, normal CLI launch, model request, durable cutover or real user data.")
        with (base / "native-az.json").open("x") as f:
            json.dump(report, f, indent=2)
            f.write("\n")
        print(json.dumps(report), flush=True)


if __name__ == "__main__":
    main()
