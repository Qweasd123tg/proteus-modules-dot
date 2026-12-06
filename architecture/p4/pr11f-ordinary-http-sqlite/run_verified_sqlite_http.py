"""Run only an already built exact fixture; mount pinned inputs as files, not donor roots."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

w = Path(__file__).resolve().parent.parent
test = "app_server::http::tests::migrated_text::ordinary_http_send_with_verified_sqlite_birth"
reference = w / "proteus-source-cache/p102b-modules-private-oQTWaZuc/debug/proteus-reference-module"
reference_sha256 = "bcf0b16a2b63cc3c3649d9edb67bbca4940ff551437562013cd3d608c526545f"

def sha(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def regular(path):
    p = Path(path)
    assert p.is_absolute() and p.resolve(strict=True) == p and p.is_file(), ("expected canonical file", p)
    return p

def main():
    p = argparse.ArgumentParser()
    p.add_argument("binary", type=regular)
    p.add_argument("binary_sha256")
    p.add_argument("descriptor", type=regular)
    p.add_argument("descriptor_sha256")
    p.add_argument("canonical_seed_sha256")
    p.add_argument("--artifacts", type=Path)
    a = p.parse_args()
    assert sha(a.binary) == a.binary_sha256
    assert sha(reference) == reference_sha256
    assert sha(a.descriptor) == a.descriptor_sha256
    assert len(a.canonical_seed_sha256) == 64 and set(a.canonical_seed_sha256) <= set("0123456789abcdef")
    descriptor = json.loads(a.descriptor.read_bytes())
    assert set(descriptor) == {"marker","marker_sha256","stage","receipt","verifier","verifier_sha256"}
    sources = {k: regular(descriptor[k]) for k in ("marker","stage","receipt","verifier")}
    assert len(set(sources.values())) == 4
    before = {k: sha(path) for k,path in sources.items()}
    assert before["marker"] == descriptor["marker_sha256"]
    assert before["verifier"] == descriptor["verifier_sha256"]

    artifacts = a.artifacts or Path(tempfile.mkdtemp(prefix="native-run.", dir=Path(__file__).resolve().parent))
    assert artifacts.is_absolute() and artifacts.resolve(strict=True) == artifacts
    assert artifacts.is_dir() and not artifacts.stat().st_mode & 0o077 and not list(artifacts.iterdir())
    print(artifacts, flush=True)

    cmd = ["/usr/bin/bwrap", "--die-with-parent", "--dev", "/dev", "--proc", "/proc",
           "--ro-bind", "/usr", "/usr", "--symlink", "usr/lib", "/lib",
           "--symlink", "usr/lib64", "/lib64", "--symlink", "usr/bin", "/bin",
           "--ro-bind", str(a.binary), "/runner/http-libtest",
           "--ro-bind", str(reference), "/runner/reference-module",
           "--ro-bind", str(a.descriptor), "/runner/trusted-descriptor.json",
           "--bind", str(artifacts), "/artifacts", "--tmpfs", "/tmp",
           "--chdir", "/artifacts", "--clearenv", "--setenv", "PATH", "/usr/bin",
           "--setenv", "HOME", "/artifacts", "--setenv", "TMPDIR", "/tmp",
           "--setenv", "PROTEUS_TEST_REFERENCE_MODULE", "/runner/reference-module",
           # Only needed as an uninstantiated declaration in test_model::config.
           # The HTTP fixture removes it before discovery; no old worker is mounted.
           "--setenv", "PROTEUS_TEST_SESSION_STORAGE_MODULE", "/unavailable/old-worker",
           "--setenv", "PROTEUS_TEST_MIGRATED_TEXT_DESCRIPTOR", "/runner/trusted-descriptor.json",
           "--setenv", "PROTEUS_TEST_MIGRATED_TEXT_SEED_SHA256", a.canonical_seed_sha256,
           "--setenv", "PROTEUS_TEST_MIGRATED_TEXT_ARTIFACT_DIR", "/artifacts"]
    prepared = sources["stage"].parent
    assert sources["receipt"].parent == prepared
    assert {item.name for item in prepared.iterdir()} == {sources["stage"].name, sources["receipt"].name}
    assert not prepared.stat().st_mode & 0o077
    for path in (sources["marker"], sources["verifier"], prepared):
        cmd += ["--ro-bind", str(path), str(path)]
    cmd += ["--", "/runner/http-libtest", "--ignored", "--exact", test, "--test-threads=1", "--nocapture"]
    with (artifacts/"http-test.log").open("wb") as out:
        run = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, timeout=45)
    after = {k: sha(path) for k,path in sources.items()}
    assert before == after, ("trusted fixture files changed", before, after)
    log = (artifacts/"http-test.log").read_text(errors="replace")
    print(log, end="")
    assert run.returncode == 0 and "1 passed; 0 failed;" in log
    result = json.loads((artifacts/"http-receipt.json").read_text())
    assert result["one_ordinary_send"] and result["exact_cold_history_matches"]
    assert result["canonical_seed_sha256"] == a.canonical_seed_sha256
    proof = {"exact_test":test,"binary_sha256":a.binary_sha256,"descriptor_sha256":a.descriptor_sha256,
             "reference_sha256":reference_sha256,"sources_before_and_after":before,
             "native_log_sha256":sha(artifacts/"http-test.log"),
             "typed_http_receipt_sha256":sha(artifacts/"http-receipt.json"),
             "typed_http_receipt":result}
    (artifacts/"isolated-run-receipt.json").write_text(json.dumps(proof,indent=2)+"\n")
    print(json.dumps(proof,indent=2))

if __name__ == "__main__":
    main()
