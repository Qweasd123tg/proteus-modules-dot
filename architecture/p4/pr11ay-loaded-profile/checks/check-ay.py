#!/usr/bin/env python3
"""Compare native Core profile-binding witnesses in fresh processes, on owned synthetic input.
Not a production launcher, Desktop, migration activation, writer, or performance benchmark.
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
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
FLOOR = 2 << 30
HEX = re.compile(r"[0-9a-f]{64}")
RESULT = re.compile(r"^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out; finished in [^\n]+$", re.M)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(file):
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def pinned(file, expected):
    file = file.resolve(strict=True)
    require(file.is_file() and os.access(file, os.X_OK) and HEX.fullmatch(expected),
            "expected an executable and independent lowercase SHA-256")
    with file.open("rb") as stream:
        require(stream.read(4) == b"\x7fELF", "expected native ELF")
    require(digest(file) == expected, "executable digest mismatch")
    return file


def disk():
    require(all(shutil.disk_usage(p).free > FLOOR for p in (HERE, "/tmp")), "2 GiB free space floor")


def mkdir(path):
    path.mkdir(mode=0o700)
    return path


def run(exe, test, cwd, env, log):
    disk()
    listing = subprocess.run([str(exe), "--list", "--exact", test], cwd=cwd, env=env,
                             capture_output=True, text=True, timeout=30, check=True)
    require(listing.stdout.splitlines().count(test + ": test") == 1,
            "exact native libtest target absent")
    with log.open("x") as out:
        proc = subprocess.Popen([str(exe), "--exact", test, "--ignored", "--nocapture",
                                 "--test-threads=1"], cwd=cwd, env=env,
                                stdout=out, stderr=subprocess.STDOUT, start_new_session=True)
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
    require(rc == 0 and raw.splitlines().count("running 1 test") == 1
            and len(RESULT.findall(raw)) == 1, f"native witness failed; private diagnostic: {log}")
    disk()
    return proc.pid, raw

TEST = "app_server::startup::loaded_profile::tests::real_profile_binding_from_saved_config"
MARKS = ("AY_PROFILE_BINDING_SHA256", "AY_EFFECTIVE_SHA256")
CASES = (("first", "leaf/a~b", "normal"), ("reopen", "leaf/a~b", "normal"),
         ("mode", "leaf/a~b", "plan"), ("twin", "leaf/twin~b", "normal"))


def inputs(base):
    root = mkdir(base / "fixture")
    workspace = mkdir(root / "workspace")
    mkdir(workspace / "saved-chat")
    (root / "profile.toml").write_text('include = "roles.toml"\n', encoding="utf-8")
    leaf = ('config = { profile = {name = "ay-synthetic-leaf"}, '
            'modules = {session_storage = "ay.synthetic.storage"}, permissions = {mode = "normal"} }\n')
    roles = '[[agent_control.roles]]\nname = "parent"\ndescription = "synthetic parent"\n'
    for name in ("leaf/a~b", "leaf/twin~b"):
        roles += ('\n[[agent_control.roles.config.agent_control.roles]]\n'
                  + f'name = "{name}"\ndescription = "synthetic leaf"\n' + leaf)
    (root / "roles.toml").write_text(roles, encoding="utf-8")
    return root, workspace


def unchanged(root):
    return sorted((str(p.relative_to(root)), digest(p) if p.is_file() else None)
                  for p in root.rglob("*"))


def markers(raw):
    lines = [s for s in raw.splitlines() if s.startswith("AY_")]
    require(len(lines) == len(MARKS), "missing, duplicate, or unrecognized witness field")
    result = []
    for mark in MARKS:
        values = [s[len(mark) + 1:] for s in lines if s.startswith(mark + "=")]
        require(len(values) == 1 and HEX.fullmatch(values[0]), f"invalid {mark}")
        result.append(values[0])
    return tuple(result)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--core-elf", required=True, type=Path)
    ap.add_argument("--core-sha256", required=True)
    args = ap.parse_args()
    os.umask(0o077)
    disk()
    exe = pinned(args.core_elf, args.core_sha256)
    with (HERE.parent / "native.lock").open("ab") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        base = Path(tempfile.mkdtemp(prefix="run-", dir=HERE))
        print("private run directory:", base, flush=True)
        root, workspace = inputs(base)
        before = unchanged(root)
        # Fresh processes see the same empty private HOME and the same absolute fixture
        # path. Changing a home-relative resolved configuration would confound comparisons.
        home = mkdir(base / "home")
        seen, values, evidence = set(), {}, []
        for label, role, mode in CASES:
            work = mkdir(base / label)
            temp = mkdir(work / "tmp")
            env = dict(HOME=str(home), TMPDIR=str(temp), PATH="/usr/bin:/bin",
                       PROTEUS_AY_ROOT=str(root), PROTEUS_AY_ROLE=role, PROTEUS_AY_MODE=mode)
            pid, raw = run(exe, TEST, workspace, env, work / "libtest.log")
            require(pid not in seen, "unexpected repeated native process identity")
            seen.add(pid)
            values[label] = markers(raw)
            require(unchanged(root) == before, "profile, include, workspace or saved alias changed")
            evidence.append(dict(scenario=label, selected_role=role, permission_mode=mode, exact_test_passed=True))
        require(values["first"] == values["reopen"], "independent same-choice processes disagree")
        require(all(a != b for a, b in zip(values["first"], values["mode"])),
                "effective mode not distinguished in both witnesses")
        require(values["first"][0] != values["twin"][0], "distinct role chain not distinguished")
        require(values["first"][1] == values["twin"][1], "identical effective leaves differ")
        require(digest(exe) == args.core_sha256, "native test binary changed")
        summary = dict(test=TEST, core_elf_sha256=args.core_sha256, passed=4,
                       four_distinct_processes=True, same_choice_reproducible=True,
                       changed_mode_changes_effective_digest_and_binding=True,
                       equal_effective_leaves_keep_distinct_role_binding=True, fixture_unchanged=True,
                       cases=evidence,
                       scope="Native Core libtest with the real profile loader on isolated synthetic files; "
                             "not an actual CLI launch, admission, activation, writer, or Desktop.")
        with (base / "native-ay.json").open("x") as f:
            json.dump(summary, f, indent=2)
            f.write("\n")
        print(json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
