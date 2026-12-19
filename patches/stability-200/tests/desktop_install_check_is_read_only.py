"""Run exact Desktop installer --check with explicit version, without network."""
from pathlib import Path
import fcntl
import json
import os
import subprocess
import sys
import tempfile


def run(script, home, prefix, version="0.2.0", extra=()):
    return subprocess.run([sys.executable, "-B", str(script), "install", "--prefix", str(prefix),
                           "--version", version, "--check", *extra],
                          env={"HOME": str(home), "PATH": "/usr/bin:/bin"},
                          capture_output=True, encoding="utf-8", timeout=12)


def check(script, fixed):
    with tempfile.TemporaryDirectory(prefix="proteus-update-check-") as directory:
        home = Path(directory)
        fresh = home / "fresh"
        result = run(script, home, fresh)
        assert result.returncode == 0 and "0.2.0" in result.stdout, result
        assert fresh.exists() != fixed
        if not fixed:
            assert (fresh/"share/proteus/.install.lock").is_file()

        prefix = home / "active"
        location = prefix / "share/proteus"
        snapshot = location / "versions/release-fixture"
        snapshot.mkdir(parents=True)
        record = snapshot / ".installed.json"
        record.write_text(json.dumps({"version":"0.2.0","cli":True}), encoding="utf-8")
        (location/"current").symlink_to("versions/release-fixture")
        location.chmod(0o555)
        try:
            # Under the ordinary non-root test runner check need not own the prefix.
            if not os.access(location, os.W_OK):
                for version, phrase in (("0.2.0","Обновлений нет"), ("0.2.1","Доступен Proteus 0.2.1")):
                    result = run(script, home, prefix, version)
                    assert (result.returncode == 0) == fixed, result
                    if fixed:
                        assert phrase in result.stdout
                assert not (location/".install.lock").exists()
        finally:
            location.chmod(0o755)

        with (location/".install.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX|fcntl.LOCK_NB)
            result = run(script, home, prefix)
            assert (result.returncode == 0) == fixed, result
            assert ("Обновлений нет" in result.stdout if fixed else "Уже идёт обновление" in result.stderr)
        (snapshot/".installed.json").unlink()
        result = run(script, home, prefix)
        assert result.returncode != 0 and "Нет управляемой версии" in result.stderr, result
        assert not any(location.glob(".install-*"))
        print("after: read-only checks remain read-only" if fixed else
              "before: fresh check creates lock and read-only checks fail")


if __name__ == "__main__":
    check(Path(sys.argv[1]), False)
    check(Path(sys.argv[2]), True)
