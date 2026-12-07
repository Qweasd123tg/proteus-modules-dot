"""Fixed workspace and ref for the local test, never a general Git command tool."""
from pathlib import Path
import re
import subprocess
import tempfile

REF = "refs/proteus/checkpoints/synthetic"
NAME = "fixture.txt"
BEFORE = b"committed synthetic content\n"
AFTER = b"changed synthetic content\n"
GIT = "/usr/bin/git"
OID = re.compile(rb"[0-9a-f]{40}")

def git(root, *args, index=None, stdin=None, strict=True):
    repo = root / "repo"
    env = {
        "HOME": str(root), "XDG_CONFIG_HOME": str(root),
        "PATH": "/usr/bin:/bin", "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0",
        "GIT_AUTHOR_NAME": "Proteus fixture", "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
        "GIT_COMMITTER_NAME": "Proteus fixture", "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
        "GIT_AUTHOR_DATE": "2000-01-01T00:00:00Z", "GIT_COMMITTER_DATE": "2000-01-01T00:00:00Z",
        "LC_ALL": "C",
    }
    if index is not None:
        env["GIT_INDEX_FILE"] = str(index)
    proc = subprocess.run(
        [GIT, "--git-dir=" + str(repo / ".git"), "--work-tree=" + str(repo),
         "-c", "core.hooksPath=/dev/null", *args],
        cwd=repo, env=env, input=stdin, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, check=False, timeout=3,
    )
    if strict and proc.returncode != 0:
        raise AssertionError((args, proc.returncode, proc.stderr))
    return proc.stdout.strip() if strict else proc

def repo_init(root):
    repo = root / "repo"
    repo.mkdir(mode=0o700)
    git(root, "init", "--initial-branch=fixture", "--object-format=sha1")
    (repo / NAME).write_bytes(BEFORE)
    (repo / "unrelated").write_bytes(b"committed sibling\n")
    git(root, "add", "--", NAME, "unrelated")
    git(root, "commit", "-m", "synthetic baseline")
    (repo / NAME).write_bytes(AFTER)
    (repo / "unrelated").write_bytes(b"staged sibling (not checkpointed)\n")
    git(root, "add", "--", "unrelated")
    (repo / "untracked").write_bytes(b"not checkpointed\n")

def current(root):
    p = git(root, "rev-parse", "--verify", "--quiet", REF, strict=False)
    if p.returncode == 1 and not p.stdout and not p.stderr:
        return None
    oid = p.stdout.strip()
    assert p.returncode == 0 and OID.fullmatch(oid), p.stderr
    return oid

def checkpoint(root, owner):
    """Only called inside the exact synthetic fixture after its normal Core policy."""
    repo = root / "repo"
    path = repo / NAME
    assert not repo.is_symlink() and not (repo / ".git").is_symlink()
    assert path.is_file() and not path.is_symlink()
    snapshot = path.read_bytes()
    assert snapshot == AFTER
    head = git(root, "rev-parse", "HEAD")
    assert OID.fullmatch(head)
    with tempfile.TemporaryDirectory(prefix="effect-index-", dir=root) as scratch:
        alt_index = Path(scratch) / "index"
        git(root, "read-tree", head.decode(), index=alt_index)
        blob = git(root, "hash-object", "-w", "--stdin", stdin=snapshot)
        assert OID.fullmatch(blob)
        git(root, "update-index", "--cacheinfo", "100644," + blob.decode() + "," + NAME,
            index=alt_index)
        tree = git(root, "write-tree", index=alt_index)
        assert OID.fullmatch(tree)
    message = "Proteus synthetic checkpoint " + owner
    prior = current(root)
    if prior is None:
        commit = git(root, "commit-tree", tree.decode(), "-p", head.decode(), "-m", message)
        assert OID.fullmatch(commit)
        git(root, "update-ref", "--create-reflog", REF, commit.decode(), "0" * 40)
        return ("created", commit.decode(), tree.decode())
    if (git(root, "show", "-s", "--format=%T%n%P%n%B", prior.decode()).decode().splitlines()
            != [tree.decode(), head.decode(), message]):
        return ("conflict", prior.decode(), None)
    return ("unchanged", prior.decode(), tree.decode())
