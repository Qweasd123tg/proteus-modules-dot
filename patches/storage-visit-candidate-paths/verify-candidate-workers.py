"""Run identical read-only catalogs through two real worker binaries."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile


class Worker:
    def __init__(self, binary, backend, cwd):
        self.backend = backend
        self.seq = 0
        self.process = subprocess.Popen([binary], cwd=cwd, stdin=subprocess.PIPE,
                                        stdout=subprocess.PIPE)
        self.call("initialize", {
            "protocol_version": "v3", "component_id": "fixture",
            "exports": [{"slot": "session_storage", "module_id": backend,
                         "contract_version": "v2", "composition": "select_one",
                         "module_config": {}, "host_features": []}],
        })

    def call(self, method, params):
        key = f"h:7:{self.seq}"
        self.seq += 1
        if method != "initialize":
            params = {"export": {"slot": "session_storage", "module_id": self.backend},
                      "lineage": {"root_invocation_id": key, "parent_invocation_id": None, "depth": 0},
                      "params": params}
        message = {"jsonrpc": "2.0", "id": key, "method": method, "params": params}
        self.process.stdin.write(json.dumps(message).encode() + b"\n")
        self.process.stdin.flush()
        response = json.loads(self.process.stdout.readline())
        assert response["id"] == key and "result" in response, response
        return response["result"]

    def execute(self, operation, **params):
        return self.call("execute", {"operation": operation, **params})

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.process.stdin.close()
        try:
            assert self.process.wait(timeout=10) == 0
        finally:
            if self.process.poll() is None:
                self.process.kill()


def main():
    previous, current = [Path(arg).resolve() for arg in sys.argv[1:]]
    for backend in ("jsonl", "sqlite"):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspaces = [root / name for name in ("workspace-a", "workspace-б", "workspace-empty")]
            for workspace in workspaces:
                workspace.mkdir()
            config = root / "config"
            config.mkdir()
            ids = [f"{i}0000000-0000-4000-8000-000000000000" for i in (1, 2, 3)]
            locators = []
            with Worker(previous, backend, root) as setup:
                for session_id, workspace in zip(ids, [workspaces[0], workspaces[0], workspaces[1]]):
                    descriptor = setup.execute("create", config_root=str(config),
                                               workspace_path=str(workspace), session_id=session_id,
                                               parent_session_id=None)["descriptor"]
                    writer = setup.execute("acquire_writer", session=descriptor["session"])
                    setup.execute("release_writer", lease=writer["lease"])
                    locators.append(Path(descriptor["local_path"]))
            (locators[0].parent / "ignored-file").write_text("fixture")
            (locators[0].parent / "invalid-session-directory").mkdir()
            scenarios = [(None, ids), (str(workspaces[0]), ids[:2]),
                         (str(workspaces[1]), ids[2:]), (str(workspaces[2]), [])]
            with Worker(previous, backend, root) as old, Worker(current, backend, root) as new:
                for workspace, expected in scenarios:
                    fields = {"config_root": str(config), "workspace_path": workspace}
                    before = old.execute("list_candidates", **fields)
                    after = new.execute("list_candidates", **fields)
                    assert before == after
                    assert sorted(s["session"]["session_id"] for s in after["sessions"]) == expected, after
            print(f"{backend}: {len(scenarios)} catalog replies match")


if __name__ == "__main__":
    main()
