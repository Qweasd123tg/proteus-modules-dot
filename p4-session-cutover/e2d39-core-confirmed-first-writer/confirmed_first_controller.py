"""Run the E2d35 isolation oracle against the E2d38 matched-first test."""
import argparse
import hashlib
import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile

DURABLE_SHA256 = "1f48d9c95208baef41ab26d7427282878f7a45f8a9c6d54c204f58615894cb70"
TEST = ("app_server::http::tests::migrated_text::selected_sdk"
        "::e2d38_ordinary_send_persists_from_matched_confirmed_first")


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def module(path):
    assert digest(path) == DURABLE_SHA256
    spec = importlib.util.spec_from_file_location("e2d35", path)
    assert spec and spec.loader
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("durable_controller", type=Path)
    parser.add_argument("prior_controller", type=Path)
    parser.add_argument("elf", nargs=4, type=Path, metavar="ELF")
    parser.add_argument("--core-sha256", required=True)
    parser.add_argument("--sdk-sha256", required=True)
    parser.add_argument("--child", choices=("publish", "resume"))
    parser.add_argument("--backend", choices=("jsonl", "sqlite"))
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("requires Python assertions")
    args.durable_controller = args.durable_controller.resolve(strict=True)
    args.prior_controller = args.prior_controller.resolve(strict=True)
    durable = module(args.durable_controller)
    earlier = durable.previous(args.prior_controller)
    earlier.TEST = TEST
    bins = [p.resolve(strict=True) for p in args.elf]
    assert tuple(map(digest, bins)) == (
        args.core_sha256, args.sdk_sha256, durable.REFERENCE, durable.LEGACY,
    )

    if args.child:
        assert args.root and args.backend
        old_phase = earlier.phase

        def phase(root, phase_name, backend, executables):
            result = old_phase(root, phase_name, backend, executables)
            assert result["report"].get("matched_first_constructor") is (
                True if phase_name == "resume" else None
            )
            output = root / phase_name
            if phase_name == "resume":
                proof = earlier.record(output, "matched-first.json")
                assert proof["init"]["backend"] == backend
                assert proof["request"]["expected_session_id"] == result["boot"]["launch"]["binding"]["session_id"]
                assert proof["reply"]["terminal"] == result["boot"]["launch"]["expected_head"]["receipt"]
                assert proof["reply"]["state"] == result["boot"]["seed"]["seed"]
            else:
                assert not (output / "matched-first.json").exists()
            return result

        earlier.phase = phase
        durable.child(earlier, args.root.resolve(strict=True), args.child, args.backend, bins)
        return

    assert not args.root and not args.backend

    def fresh(p, root, phase, kind, old, row, sdk_hash):
        cmd = [
            sys.executable, "-I", "-B", str(Path(__file__).resolve()),
            str(args.durable_controller), str(old), *map(str, row),
            "--core-sha256", args.core_sha256, "--sdk-sha256", sdk_hash,
            "--child", phase, "--backend", kind, "--root", str(root),
        ]
        with subprocess.Popen(cmd, cwd=root, env={"PATH": "/usr/bin:/bin"}) as proc:
            try:
                assert proc.wait(timeout=115) == 0
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
            controller = proc.pid
        pids = p.record(root / phase, "phase-oracle.json")["pids"]
        assert pids[0] == controller and len(set(pids)) == 3
        p.reaped(*pids)

    durable.fresh = fresh
    import os
    os.umask(0o077)
    with tempfile.TemporaryDirectory(prefix="proteus-e2d38-") as root:
        for kind in ("jsonl", "sqlite"):
            durable.pair(earlier, earlier.mk(Path(root), kind), kind, args.prior_controller, bins, args.sdk_sha256)
            print(f"E2D38_MATCHED_FIRST={kind}:native-sdk-confirmed-first-continuation", flush=True)


if __name__ == "__main__":
    main()
