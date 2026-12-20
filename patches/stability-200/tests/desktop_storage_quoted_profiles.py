"""Compare the real storage-migration CLI on ordinary alternative TOML spellings."""
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib

profiles = [
    '["modules"] # comments stay\ncontext = "simple"\n',
    "[ 'modules' ]\r\ncontext = 'simple'\r\n",
    '"modules" = { context = "simple" }\n',
    "'modules' = { context = 'simple' }\n",
    '["modules"]\n',
    'modules.context = "simple"\n',
    '"modules".context = "simple"\n',
]
controls = [
    '[modules]\ncontext = "simple"\n',
    'modules = { context = "simple" }\n',
    'instructions = """\n["modules"]\n"""\n[modules]\ncontext = "simple"\n',
    '[modules]\nsession_storage = "sqlite"\n',
]


def migrate(script, source, expected_ok):
    with tempfile.TemporaryDirectory(prefix="proteus-toml-layout-") as directory:
        home = Path(directory)
        profile = home / "local.config.toml"
        profile.write_bytes(source.encode())
        command = [sys.executable, "-B", str(script), "upgrade-storage", str(profile), "--home", str(home)]
        result = subprocess.run(command, text=True, capture_output=True, timeout=10)
        assert (result.returncode == 0) == expected_ok, result
        out = profile.read_bytes()
        if not expected_ok:
            assert out == source.encode() and "add session storage" in result.stderr
            return out
        stored = tomllib.loads(out.decode())
        original = tomllib.loads(source)
        expected = dict(original["modules"])
        expected.setdefault("session_storage", "conversation")
        assert stored["modules"] == expected, stored
        if expected["session_storage"] == "conversation":
            assert stored["components"]["session-storage"]["exports"]["session_storage"] == {"conversation": {}}
        if "# comments stay" in source:
            assert b"# comments stay" in out
        if "\r\n" in source:
            assert b"\n" not in out.replace(b"\r\n", b"")
        repeated = subprocess.run(command, text=True, capture_output=True, timeout=10)
        assert repeated.returncode == 0 and profile.read_bytes() == out
        return out


if __name__ == "__main__":
    before, after = [Path(arg) for arg in sys.argv[1:3]]
    for src in profiles:
        migrate(before, src, False)
        migrate(after, src, True)
    for src in controls:
        assert migrate(before, src, True) == migrate(after, src, True)
    print("7/7 formerly failing layouts, 4 unchanged controls and repeat-run idempotence")
