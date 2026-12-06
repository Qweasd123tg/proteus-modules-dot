#!/usr/bin/env python3
"""Run the exact Core *binary libtest* on an owned AY-style profile and AZ's real synthetic saved-tab ID.
The test parses CLI arguments; it does not start a server, perform a product restart, or open/write the chat.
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

HERE = Path(__file__).resolve().parent
TEST = "tests::commands::saved_profile_http_cli_parses_explicit_resume_without_starting_provider"
HEX = re.compile(r"[0-9a-f]{64}")
OK = re.compile(r"^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out; finished in [^\n]+$", re.M)
FIELDS = ("BA_BINDING_SHA256", "BA_EFFECTIVE_SHA256")
CASES = (("first", "normal"), ("overridden", "plan"), ("repeat", "normal"))


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def disk():
    need(all(shutil.disk_usage(p).free > 2 << 30 for p in (HERE, "/tmp")), "2 GiB free-space floor")


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def pin(path, checksum):
    path = path.absolute()
    need(path.resolve(strict=True) == path and stat.S_ISREG(path.lstat().st_mode)
         and isinstance(checksum, str) and HEX.fullmatch(checksum) and digest(path) == checksum,
         "independent file pin mismatch or noncanonical file")
    return path


def stock(report, report_sha, backend):
    report = pin(report, report_sha)
    need(report.name == "native-az.json" and report.parent.name.startswith("run-"),
         "supply a complete retained synthetic AZ run, not a user's session")
    az = json.loads(report.read_bytes())
    info = az["backends"][backend]
    need(az["result"] == "passed" and info["stock_address_independently_matched"] is True
         and info["unchanged_after_each_reader"] is True and info["source_revision"] ==
         {"session_seq": 7, "history_revision": 1}, "AZ stock verification missing")
    lane = report.parent / backend
    oracle = pin(lane / "control" / "stock.json", info["stock_oracle_sha256"])
    manifest = pin(lane / "prepared" / "prepared-bundle.json", info["independently_prepared_manifest_sha256"])
    addr = json.loads(oracle.read_bytes())["stock_address"]
    slot, workspace = Path(addr["session_dir"]), Path(addr["workspace_path"])
    ground = json.loads(json.loads(manifest.read_bytes())["session"]["key"])
    box = lane / "producer" / "tmp"
    # Reject foreign trees before touching paths named by the two independent sources.
    need(workspace.parent == box and re.fullmatch(r"\.tmp[A-Za-z0-9]+", workspace.name)
         and slot.is_relative_to(box) and len(slot.relative_to(box).parts) == 4
         and slot.parents[1].name == "sessions" and re.fullmatch(r"[0-9]{1,12}", slot.name)
         and ground["path"] == str(slot) and ground["workspace"] == str(workspace),
         "not the synthetic producer's original stock session address")
    need(box.resolve(strict=True) == box and workspace.resolve(strict=True) == workspace
         and workspace.is_dir() and not tuple(workspace.iterdir())
         and slot.resolve(strict=False) == slot and not os.path.lexists(slot),
         "producer workspace not preserved or old stock slot unexpectedly present")
    return workspace, slot, info["stock_oracle_sha256"]


def mkdir(path):
    path.mkdir(mode=0o700)
    return path


def fixture(base):
    root = mkdir(base / "profile")
    (root / "profile.toml").write_text('include = "roles.toml"\n')
    leaf = ('config = { profile = {name = "ay-synthetic-leaf"}, '
            'modules = {session_storage = "ay.synthetic.storage"}, permissions = {mode = "normal"} }\n')
    roles = '[[agent_control.roles]]\nname = "parent"\ndescription = "synthetic parent"\n'
    for name in ("leaf/a~b", "leaf/twin~b"):
        roles += ('\n[[agent_control.roles.config.agent_control.roles]]\n'
                  + f'name = "{name}"\ndescription = "synthetic leaf"\n' + leaf)
    (root / "roles.toml").write_text(roles, encoding="utf-8")
    return root


def inventory(root):
    entries = sorted(root.iterdir())
    need([p.name for p in entries] == ["profile.toml", "roles.toml"]
         and all(stat.S_ISREG(p.lstat().st_mode) for p in entries), "profile fixture mutated")
    return tuple(digest(p) for p in entries)


def parse(raw):
    seen = [s.split("=", 1) for s in raw.splitlines() if s.startswith("BA_")]
    need(len(seen) == len(FIELDS) and all(len(kv) == 2 and kv[0] in FIELDS and HEX.fullmatch(kv[1])
         for kv in seen) and len(dict(seen)) == len(FIELDS), "missing/duplicate/unexpected CLI witness field")
    return tuple(dict(seen)[k] for k in FIELDS)


def run(exe, cwd, env, log):
    disk()
    listed = subprocess.run([exe, "--list", "--exact", TEST], cwd=cwd, env=env,
                            check=True, capture_output=True, text=True, timeout=30)
    need(listed.stdout.splitlines().count(TEST + ": test") == 1, "exact binary libtest not present")
    with log.open("x") as out:
        proc = subprocess.Popen([exe, "--exact", TEST, "--ignored", "--nocapture", "--test-threads=1"],
                                cwd=cwd, env=env, stdout=out, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            rc = proc.wait(timeout=45)
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGTERM)
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait()
    raw = log.read_text(encoding="utf-8")
    need(rc == 0 and raw.splitlines().count("running 1 test") == 1 and len(OK.findall(raw)) == 1,
         f"exact binary libtest failed; private diagnostic: {log}")
    disk()
    return proc.pid, parse(raw)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--core-elf", type=Path, required=True)
    p.add_argument("--core-sha256", required=True)
    p.add_argument("--az-report", type=Path, required=True)
    p.add_argument("--az-report-sha256", required=True)
    p.add_argument("--backend", choices=("jsonl", "sqlite"), default="jsonl")
    opts = p.parse_args()
    os.umask(0o077)
    disk()
    exe = pin(opts.core_elf, opts.core_sha256)
    with exe.open("rb") as f:
        need(f.read(4) == b"\x7fELF" and os.access(exe, os.X_OK), "expected an executable native ELF")
    with (HERE.parent / "native.lock").open("ab") as gate:
        fcntl.flock(gate, fcntl.LOCK_EX | fcntl.LOCK_NB)
        before = stock(opts.az_report, opts.az_report_sha256, opts.backend)
        workspace, slot, oracle_sha = before
        base = Path(tempfile.mkdtemp(prefix="run-", dir=HERE))
        print("private run directory:", base, flush=True)
        root, home = fixture(base), mkdir(base / "home")
        input_pins, results, pids = inventory(root), {}, set()
        for label, mode in CASES:
            work = mkdir(base / label)
            env = dict(PATH="/usr/bin:/bin", HOME=str(home), TMPDIR=str(mkdir(work / "tmp")),
                       PROTEUS_BA_ROOT=str(root), PROTEUS_BA_WORKSPACE=str(workspace),
                       PROTEUS_BA_RESUME=str(slot), PROTEUS_BA_MODE=mode)
            pid, results[label] = run(exe, workspace, env, work / "libtest.log")
            need(pid not in pids and inventory(root) == input_pins
                 and stock(opts.az_report, opts.az_report_sha256, opts.backend) == before,
                 "test processes not independent, or verified source/config changed")
            pids.add(pid)
        need(results["first"] == results["repeat"], "equivalent fresh CLI processes disagree")
        need(all(a != b for a, b in zip(results["first"], results["overridden"])),
             "explicit mode switch not reflected in both bindings")
        pin(exe, opts.core_sha256)
        summary = dict(result="passed", test=TEST, passed=len(CASES), core_binary_libtest_sha256=opts.core_sha256,
                       az_report_sha256=opts.az_report_sha256, stock_oracle_sha256=oracle_sha,
                       synthetic_stock_backend=opts.backend, tested_explicit_modes=[v for _, v in CASES],
                       distinct_processes=True, same_physical_profile_role_workspace_and_original_stock_address=True,
                       unchanged_profile_and_missing_donor=True, same_choice_reproducible=True,
                       switched_mode_changes_both_digests=True,
                       scope="Binary libtest invokes stock CLI parser, real profile load and permission resolution. "
                             "Does not start the product, listener, provider or writer, reopen a chat or activate P4.")
        with (base / "native-ba.json").open("x") as fp:
            json.dump(summary, fp, indent=2)
            fp.write("\n")
        print(json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
