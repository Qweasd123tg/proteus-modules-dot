"""Test-only glue: real fenced producer then unchanged exact E2c1 read."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import sys
import tempfile

E2C1 = "8d4c7e15649b7eff9e908b59e1c9c3c1915723e6abc3bbe4cf361953f3f2c88f"
T_MARK = "E2C2_PRODUCTION_COMMIT"
HARD = 2 << 30


def check(args):
    chosen = args.e2c1_controller.resolve(strict=True)
    def need(ok):
        if not ok:
            raise RuntimeError("producer HTTP oracle rejected a result")
    need(hashlib.sha256(chosen.read_bytes()).hexdigest() == E2C1)
    c = runpy.run_path(str(chosen))
    h = c["load_helper"](args.e0b_controller, c["E0B"])
    e2 = c["load_helper"](args.e2a_controller, c["E2A"])
    pins = dict(core=args.core_sha256, fixture=args.fixture_sha256, worker=args.worker_sha256)
    native = {k: h["elf"](getattr(args, k+"_elf"), v) for k, v in pins.items()}
    need(len(set(native.values())) == 3)
    checks = []
    original = h["libtest"]

    def libtest(exe, test, cwd, env, expected):
        if test != c["T_FIXTURE"]:
            return original(exe, test, cwd, env, expected)
        result = original(exe, test, cwd, dict(env, PROTEUS_E2C2_USE_COORDINATOR="1"), [*expected, T_MARK])
        need(result.pop(T_MARK) == "confirmed")
        checks.append(test)
        return result

    h["libtest"] = libtest
    lock_path = args.native_lock.resolve(strict=True)
    with lock_path.open("rb") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        with tempfile.TemporaryDirectory(prefix="proteus-e2c2-http-") as tmp:
            base = Path(tmp).resolve()
            outcomes = {}
            for backend, shape in (("jsonl", "nested"), ("sqlite", "flat-inert")):
                need(all(shutil.disk_usage(q).free >= HARD for q in (base, lock_path.parent)))
                case = h["mkdir"](base / backend)
                outcomes[backend] = c["run"](h, e2, case, backend, shape, native)
                need(len(checks) == len(outcomes))
        for k, p in native.items():
            h["elf"](p, pins[k])
    return dict(scope="private-fenced-producer-and-unchanged-core-selected-http",
                result="passed", exact_production_coordinator_acks=len(checks),
                native_sha256=pins, cases=outcomes, test_only_harness=True,
                ordinary_cli_desktop_or_public_cutover_endpoint=False)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    for name in ("e0b-controller","e2a-controller","e2c1-controller","core-elf","fixture-elf","worker-elf","native-lock"):
        ap.add_argument("--"+name, type=Path, required=True)
    for name in ("core","fixture","worker"):
        ap.add_argument("--"+name+"-sha256", required=True)
    os.umask(0o077)
    try:
        print(json.dumps(check(ap.parse_args()), sort_keys=True))
    except (RuntimeError, ValueError, KeyError, TypeError, OSError) as e:
        print("producer HTTP check failed:", str(e) if type(e) is RuntimeError else type(e).__name__, file=sys.stderr)
        raise SystemExit(1)
