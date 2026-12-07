"""Apply the fixture-only patch to an isolated copy and check exact behavior."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent

PINS = {
    "fixture.py": "9b8ac5171f14e99736230c1a238718519bf62af216796fb04f918d5a5d271b52",
    "check.py": "c98c3bf8b6f7a58c1630e41fe87066814a2cc97f31f34ded6b5bdfadeb8bce30",
    "result.json": "769e38029aeb4cd1e7a3daa880f72afac994ffa700eb9de57154c74d90e9adb6",
}


def digest(b):
    return hashlib.sha256(b).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, required=True)
    base = p.parse_args().base
    originals = {name: (base / name).read_bytes() for name in PINS}
    assert {name: digest(body) for name, body in originals.items()} == PINS
    patch = (HERE / "0001-align-fixture-http-status.patch").read_bytes()
    with tempfile.TemporaryDirectory(prefix="p8-http-status-") as d:
        root = Path(d)
        for name in ("fixture.py", "check.py"):
            (root / name).write_bytes(originals[name])
        subprocess.run(["patch", "--batch", "--fuzz=0", "-p0"], cwd=root, input=patch,
                       check=True, capture_output=True, timeout=5)
        for name in ("fixture.py", "check.py"):
            ast.parse((root / name).read_bytes(), filename=name)

        variant = (root / "fixture.py").read_bytes()
        # Exact old implementation must fail the new test in the HTTP refusal assertion,
        # not due to an environment or transport problem.
        (root / "fixture.py").write_bytes(originals["fixture.py"])
        negative = subprocess.run([sys.executable, "-IB", "check.py"], cwd=root, capture_output=True, timeout=20)
        assert negative.returncode != 0 and not negative.stdout, negative
        assert b'assert client["reader"].post(encoded(req)) == (200, bad("denied"))' in negative.stderr
        assert b"AssertionError" in negative.stderr
        (root / "fixture.py").write_bytes(variant)
        positive = subprocess.run([sys.executable, "-IB", "check.py"], cwd=root, capture_output=True, check=True, timeout=20)
        assert not positive.stderr and positive.stdout == originals["result.json"]
    assert all((base / name).read_bytes() == body for name, body in originals.items())
    print(json.dumps({
        "fixture_patch_sha256": digest(patch),
        "patched_fixture_sha256": digest(variant),
        "syntax_checked": 2,
        "old_fixture_fails_new_assertion": "HTTP read-only start refusal checks 200, old fixture served 403",
        "http_service_refusals_with_ok_false": {"denied": 200, "not_found": 200, "conflict": 200},
        "http_invalid_frame": 400,
        "http_unrecognized_transport_path": 404,
        "original_fixture_unchanged": True,
        "positive_receipt_byte_identical_to_original": True,
        "positive_receipt": json.loads(positive.stdout),
    }, indent=2))


if __name__ == "__main__":
    main()
