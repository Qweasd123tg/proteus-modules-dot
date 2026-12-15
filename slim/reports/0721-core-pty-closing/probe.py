"""Exercise actual TUI test-lifecycle functions without starting Core or tmux."""
from __future__ import annotations

from contextlib import redirect_stdout
from pathlib import Path
import importlib.util
import io
import json
import sys
import tempfile
from unittest import mock


class SyntheticFailure(RuntimeError):
    pass


def load(source):
    spec = importlib.util.spec_from_file_location("proteus_tui_smoke_lifecycle", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.FIXTURES = Path("/local-fixtures")
    return module


def scenario(module, entry, failures, available, client, capture, missing_binary):
    with tempfile.TemporaryDirectory(dir=Path.cwd(), prefix="fixture-") as tmp:
        root = Path(tmp)
        modules = root / "modules"
        modules.mkdir()
        for name in ("session-storage", "coding-workflow", "context-pack"):
            if name != missing_binary:
                (modules / f"proteus-{name}-module").touch()
        binary = root / "synthetic-proteus"
        frontend = root / "fixture client" if client else None
        log = []
        created = []
        closed = []

        def emit(name, *data):
            log.append((name, *data))
            if name in failures:
                raise SyntheticFailure(name)

        class Terminal:
            def __init__(self, local, executable, settings, selected_frontend):
                self.label = local.name
                self.calls = {}
                self.settings = settings
                emit(f"{self.label}.constructor", str(local), str(executable), settings,
                     str(selected_frontend) if selected_frontend is not None else None)
                created.append(self.label)

            def close(self):
                closed.append(self.label)
                emit(f"{self.label}.close")

            def method(self, name, *args, **options):
                self.calls[name] = self.calls.get(name, 0) + 1
                # A callable condition belongs to the wait command, not the trace address.
                if "match" in options:
                    options = {**options, "match": bool(options["match"])}
                emit(f"{self.label}.{name}.{self.calls[name]}", list(args), options)
                if name == "exit" and self.label == "effort" and capture != "missing":
                    where = Path(self.settings["module_config"]["model"]["tui_fixture"]["capture_path"])
                    records = {
                        "ok": '{"reasoning":{"effort":"future"}}\n{"reasoning":{"effort":null}}\n',
                        "bad-json": '{"reasoning"\n',
                        "wrong": '{"reasoning":{"effort":"low"}}\n{"reasoning":{"effort":null}}\n',
                        "bad-schema": '{}\n',
                    }
                    where.parent.mkdir(exist_ok=True)
                    where.write_text(records[capture])

        for name in ("start", "wait", "keys", "send", "exit"):
            def call(self, *args, _name=name, **options):
                self.method(_name, *args, **options)
            setattr(Terminal, name, call)

        def which(binary_name):
            emit("which", binary_name)
            return "/never-run-tmux" if available else None

        def exercise_chat(terminal):
            emit("chat.exercise_chat")
            assert terminal.label == "chat"
            return "original-session"

        def exercise_resume(terminal, original):
            emit("chat.exercise_resume", original)
            assert terminal.label == "chat" and original == "original-session"

        def exercise(name):
            def task(terminal):
                emit(f"chat.{name}")
                assert terminal.label == "chat"
            return task

        stdout = io.StringIO()
        error_chain = []
        with mock.patch.multiple(
            module, Terminal=Terminal, exercise_chat=exercise_chat,
            exercise_resume=exercise_resume, exercise_cli=exercise("exercise_cli"),
            exercise_projects=exercise("exercise_projects"),
            exercise_delivery=exercise("exercise_delivery"),
        ), mock.patch.object(module.shutil, "which", side_effect=which), redirect_stdout(stdout):
            try:
                if entry == "ordinary":
                    result = module.run_scenario(root, binary, modules, frontend)
                else:
                    result = module.exercise_effort(root / "effort", binary, modules, frontend)
                assert result is None
            except BaseException as exc:
                # Attribute chain order but do not compare traceback source locations.
                while exc is not None:
                    message = str(exc).replace(str(root), "<case>")
                    error_chain.append((type(exc).__name__, message))
                    exc = exc.__context__
        names = [r[0] for r in log]
        assert created == closed, (created, closed, names)
        assert len(closed) == len(set(closed))
        for kind in created:
            assert names.count(f"{kind}.constructor") == names.count(f"{kind}.close") == 1
            assert names.index(f"{kind}.constructor") < names.index(f"{kind}.close")
        if "chat.close" in names and "effort.constructor" in names:
            assert names.index("chat.close") < names.index("effort.constructor")
        if not failures and missing_binary is None and capture == "ok" and (entry == "effort" or available):
            assert not error_chain
            assert names[-1] == "effort.close"
            assert stdout.getvalue() == "ok: selected and reset effort in actual model requests\n"
        for n in sorted(set(failures) & set(names)):
            assert ("SyntheticFailure", n) in error_chain
        if not error_chain:
            assert capture == "ok" and missing_binary is None and (entry == "effort" or available)
        return {"events": log, "error_chain": error_chain, "stdout": stdout.getvalue(),
                "names": names, "created": created, "closed": closed}, str(root)


def main():
    m = load(Path(sys.argv[1]))
    count = 0

    def row(entry, failures=(), available=True, client=False, capture="ok", missing_binary=None):
        nonlocal count
        state, root = scenario(m, entry, failures, available, client, capture, missing_binary)
        line = json.dumps((entry, failures, available, client, capture, missing_binary, state),
                          ensure_ascii=False, separators=(",", ":"), sort_keys=True)
        print(line.replace(root, "<case>"))
        count += 1
        return state["names"]

    for entry in ("ordinary", "effort"):
        for client in (True, False):
            names = row(entry, client=client)
            row(entry, available=False, client=client)
            for capture in ("missing", "bad-json", "wrong", "bad-schema"):
                row(entry, client=client, capture=capture)
            for binary in ("session-storage", "coding-workflow", "context-pack"):
                row(entry, client=client, missing_binary=binary)
            for n in names:
                row(entry, failures=(n,), client=client)
                scope = n.split(".", 1)[0]
                if scope in ("chat", "effort") and not n.endswith((".close", ".constructor")):
                    row(entry, failures=(n, f"{scope}.close"), client=client)
            for capture in ("missing", "bad-json", "wrong", "bad-schema"):
                row(entry, failures=("effort.close",), client=client, capture=capture)
    print(f"cases={count}", file=sys.stderr)


if __name__ == "__main__":
    main()
