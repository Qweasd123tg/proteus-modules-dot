#!/usr/bin/env python3
"""Synthetic offline CLI tests. The placeholder binary is deliberately never run."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
checks = []


def run_tests(root):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_AUTHOR_DATE="2001-01-01T00:00:00Z",
               GIT_COMMITTER_DATE="2001-01-01T00:00:00Z", GIT_ALLOW_PROTOCOL="", PYTHONDONTWRITEBYTECODE="1")
    source = root / "source"
    source.mkdir()
    def git(*args):
        return subprocess.check_output(["git", "-c", "user.name=Fixture", "-c",
            "user.email=fixture@example.invalid", "-c", "core.hooksPath=/dev/null", "-C", source, *args],
            env=env, stderr=subprocess.PIPE).decode().strip()
    git("init", "-q", "--object-format=sha1")
    src = source / "src.txt"
    src.write_text("source-v1\n")
    git("add", "src.txt")
    git("commit", "-qm", "fixture")
    commit, tree = git("rev-parse", "HEAD"), git("rev-parse", "HEAD^{tree}")
    bundle = root / "bundle"
    for directory in ("bin", "share"):
        (bundle/directory).mkdir(parents=True)
    shipped = bundle / "bin/proteus"
    correct = b"INERT TEST BYTES, NOT AN ELF\n"
    shipped.write_bytes(correct)
    shipped.chmod(0o755)
    manifest = bundle / "share/release-sources.json"
    digest = hashlib.sha256(correct).hexdigest()
    def save(source_commit=commit, explicit=True, core_digest=digest, dirty=False):
        obj = {"sources":{"Proteus-core":{"commit":source_commit,"dirty":dirty}}}
        if explicit:
            obj.update(build_mode="partial", build_components=["core"], binary_sha256={"proteus":core_digest})
        manifest.write_text(json.dumps(obj))
    save()
    def check(label, expected=None, pincommit=commit, pintree=tree, independent=None):
        cmd = [sys.executable, "-B", str(HERE/"verify.py"), "--bundle", str(bundle),
               "--core", str(source), "--expected-commit", pincommit, "--expected-tree", pintree]
        if independent is not None:
            cmd.extend(["--expected-shipped-sha256",independent])
        r = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=10)
        if expected is None:
            assert r.returncode == 0 and json.loads(r.stdout)["shipped_sha256"] == hashlib.sha256(shipped.read_bytes()).hexdigest(), (label,r)
        else:
            assert r.returncode != 0 and not r.stdout and expected in r.stderr, (label,r)
        checks.append(label)
    check("matching local pins + final file", independent=digest)
    check("wrong external tree refused", "checkout tree", pintree="1"*40)
    check("wrong external revision refused", "checkout commit", pincommit="2"*40)
    save(source_commit="3"*40)
    check("wrong receipt commit refused", "Core source receipt")
    save(dirty=True)
    check("dirty receipt refused", "Core source receipt")
    save(explicit=False)
    check("full release sans partial digest refused", "not a partial")
    save()
    record = json.loads(manifest.read_bytes())
    record["build_components"] = ["desktop"]
    manifest.write_text(json.dumps(record))
    check("carried-over Core not newly built refused", "not a partial")
    save()
    src.write_text("unstaged")
    check("unstaged source refused", "dirty checkout")
    src.write_text("source-v1\n")
    new = source / "untracked"
    new.write_text("untracked")
    check("untracked file refused", "dirty checkout")
    new.unlink()
    shipped.write_bytes(b"OTHER INERT BYTES")
    check("changed final bundle file refused", "differs from receipt")
    save(core_digest=hashlib.sha256(shipped.read_bytes()).hexdigest())
    check("self-consistent replacement is NOT origin proof")
    check("independent final-bytes pin refuses replacement", "differs from independent digest", independent=digest)
    shipped.unlink()
    spare = root / "spare"
    spare.write_bytes(correct)
    spare.chmod(0o755)
    shipped.symlink_to(spare)
    save()
    check("symlink to other Core refused", "REJECT:")
    return {"scope":"synthetic-file-and-git-fixtures-only","tests_passed":len(checks),
            "checks":checks,"installed_product_tested":False,"supplied_binary_executed":False}


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=HERE) as d:
        print(json.dumps(run_tests(Path(d)), indent=2))
