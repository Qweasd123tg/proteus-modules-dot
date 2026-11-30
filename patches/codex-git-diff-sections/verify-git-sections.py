"""Byte-for-byte verification against the real Context Pack workers."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HEADINGS = ["Unstaged diff stat:", "Unstaged diff:", "Staged diff stat:", "Staged diff:"]


def run(executable, root, budget):
    export = {"slot": "context", "module_id": "codex_context"}
    config = {"providers": ["git_diff"], "git_diff_max_bytes": budget, "max_context_bytes": 200_000}
    init = {"protocol_version": "v3", "component_id": "fixture", "exports": [
        {**export, "contract_version": "v3", "composition": "select_one",
         "module_config": config, "host_features": []}
    ]}
    build = {"export": export, "lineage": {"root_invocation_id": "h:7:1",
               "parent_invocation_id": None, "depth": 0},
             "params": {"task": {"text": "fixture", "cwd": str(root)},
                        "attribution": {"execution_id": "00000000-0000-0000-0000-000000000001",
                                        "agent": None}}}
    frames = []
    with subprocess.Popen([executable], cwd=root, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE) as child:
        try:
            for index, (method, params) in enumerate([("initialize", init), ("build", build)]):
                id_ = f"h:7:{index}"
                child.stdin.write((json.dumps({"jsonrpc": "2.0", "id": id_, "method": method,
                                               "params": params}) + "\n").encode())
                child.stdin.flush()
                frame = child.stdout.readline()
                response = json.loads(frame)
                assert response["id"] == id_ and "error" not in response, response
                frames.append(frame)
            child.stdin.close()
            assert child.wait(timeout=10) == 0
        finally:
            if child.poll() is None:
                child.kill()
    return frames, response["result"]["result"]["chunks"]


def git(root, *args):
    subprocess.run(["git", *args], cwd=root, check=True, stdout=subprocess.DEVNULL)


def main():
    before, after = (Path(arg).resolve() for arg in sys.argv[1:])
    with tempfile.TemporaryDirectory() as directory:
        repo = Path(directory) / "repo"
        other = Path(directory) / "not-a-repo"
        repo.mkdir()
        other.mkdir()
        git(repo, "init", "-q")
        (repo / "stage.txt").write_text("one\n")
        (repo / "working.txt").write_text("one\n")
        git(repo, "add", ".")
        git(repo, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.test",
            "-c", "commit.gpgsign=false", "commit", "-qm", "fixture")
        (repo / "stage.txt").write_text("stage " + "Ж🦀" * 200 + "\n")
        git(repo, "add", "stage.txt")
        (repo / "working.txt").write_text("work " + "Ж🦀" * 200 + "\n")
        for root, budget in [(repo, 8192), (repo, 351), (repo, 0), (other, 8192)]:
            old, _ = run(before, root, budget)
            new, chunks = run(after, root, budget)
            assert old == new
            if root == other:
                assert chunks == []
            else:
                assert len(chunks) == 1
                content = chunks[0]["content"]
                if budget == 8192:
                    assert [content.index(h) for h in HEADINGS] == sorted(content.index(h) for h in HEADINGS)
                elif budget == 351:
                    assert "bytes truncated by codex_context]" in content
                else:
                    assert content == "[truncated]"
            print(root.name, budget, len(new), sha256(b"".join(new)).hexdigest())


if __name__ == "__main__":
    main()
