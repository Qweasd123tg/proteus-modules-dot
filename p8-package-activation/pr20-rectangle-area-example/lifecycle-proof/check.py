"""Core package replacement and subsequent disable; no Desktop or install shortcut."""
import argparse
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
h = runpy.run_path(str(root / "invocation-proof/check.py"))
ID, MODULE, TOOL = (h[k] for k in ("ID", "MODULE", "TOOL"))
digest, need, server, validate, snapshot, tool_parts = (
    h[k] for k in ("digest", "need", "server", "validate", "snapshot", "tool_parts")
)
from package_check import stage

EFFECT = {"area_mm2": 187}
CORE_SHA = "d67a8c96234f7a3e2e3fb80a8f7137bcaecb1df9c695c4559243a2ca3b17b084"


def send(request, session, sequence, enabled=True):
    label = "enabled" if enabled else "disabled"
    reply = request("/send", {"id": f"geometry-lifecycle-{sequence}", "session_dir": str(session),
                              "text": f"geometry {label} witness"})
    expected = ('native geometry result: {"area_mm2":187}' if enabled
                else "disabled lookup not exposed")
    need(reply.get("ok") and reply["output"]["text"] == expected, f"wrong ordinary turn: {reply}")


def binding(view, path, *, enabled=True):
    plugin, = [item for item in view["plugins"] if item["id"] == ID]
    export, = plugin["exports"]
    need(plugin["command"] == str(path) and export["active"] == enabled
         and export["slot"] == "tool" and export["id"] == MODULE, "wrong package binding")
    need(view["tools_enabled"] == ([TOOL] if enabled else [])
         and view["permission_mode"] == "normal" and view["model"] == "geometry", "profile changed")


def rows(view):
    return view["conversation"]["messages"]


def decoded_effects(view):
    calls = {p["call"]["id"]: p["call"] for p in tool_parts(rows(view), "ToolCall")}
    results = [p["result"] for p in tool_parts(rows(view), "ToolResult")]
    need(len(calls) == len(results), "missing or duplicated effect")
    for result in results:
        call = calls[result["call_id"]]
        need(call["name"] == TOOL and call["args"] == {"width_mm": 11, "height_mm": 17}
             and result["ok"] and json.loads(result["output"]) == EFFECT, "wrong persisted tool result")
    return [result["call_id"] for result in results]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("package", "core", "core-source", "reference", "storage"):
        p.add_argument("--" + name, type=Path, required=True)
    a = p.parse_args()
    core, reference, storage = (getattr(a, key).resolve(strict=True)
                                for key in ("core", "reference", "storage"))
    need(digest(core) == CORE_SHA, "Core is not the recorded candidate")
    manifest, worker = validate(a.package)
    sources = a.core_source.resolve(strict=True) / "examples/modules"
    need(digest(sources / "component_runtime.py") ==
         "1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048", "wrong SDK fixture")
    model = root / "invocation-proof/model.py"
    need(digest(model) == "f2ef1e3087aff06e308d0569434223cbcd0459b7829a79bcdb77dbd2611e3c06",
         "model fixture changed")
    pins = {path: digest(path) for path in (core, reference, storage, worker, model)}
    with tempfile.TemporaryDirectory(prefix="p8-package-lifecycle-") as temp:
        work = Path(temp)
        old_root, new_root = work / "old-package", work / "new-package"
        for place in (old_root, new_root):
            stage(worker, place)
        _, old = validate(old_root)
        _, new = validate(new_root)
        need(old != new and digest(old) == digest(new) == digest(worker), "wrong staged copies")
        config = work / "profile.json"
        workspace = work / "workspace"
        workspace.mkdir()
        profile = {
            "active_provider": "geometry",
            "providers": {"geometry": {"provider": "geometry-model", "model": "local-fixture", "stream": False}},
            "modules": {"workflow": "coding.single_loop", "context": "simple",
                        "policy": "ask_write", "session_storage": "jsonl"},
            "agent_control": {"surface": "none"}, "tools": {"enabled": []},
            "permissions": {"mode": "normal"},
            "components": {
                "reference": {"command": str(reference), "exports": {
                    "workflow": {"coding.single_loop": {}}, "context": {"simple": {}},
                    "policy": {"ask_write": {}},
                }},
                "storage": {"command": str(storage), "exports": {"session_storage": {"jsonl": {}}}},
                "geometry-model": {"command": sys.executable, "args": ["-B", str(model), str(sources)],
                                   "exports": {"model": {"geometry-model": {}}}},
            },
        }
        config.write_text(json.dumps(profile))
        env = {k: str(work) for k in ("HOME", "PROTEUS_HOME", "PROTEUS_CONFIG_HOME", "XDG_STATE_HOME",
                                      "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "TMPDIR")}
        env.update(PATH=os.defpath, LANG="C")
        command = [str(core), "--config", str(config), "--cwd", str(workspace)]
        seed = subprocess.run(command + ["--new-session", "seed unrelated ordinary turn"],
                              env=env, cwd=workspace, stdin=subprocess.DEVNULL, capture_output=True,
                              text=True, timeout=25)
        need(seed.returncode == 0 and "synthetic seed finished" in seed.stdout, seed.stderr[-3000:])
        journal, = work.rglob("journal.jsonl")
        session = journal.parent

        def replacement(expected):
            return {"component_packages": [{
                "id": ID, "command": [str(new)], "exports": manifest["exports"],
                "replace": [{"id": ID, "command": str(old), "expected_executable": str(expected)}],
            }]}

        with server(command, env, workspace, session) as request:
            request(body={"component_packages": [{"id": ID, "command": [str(old)],
                                                  "exports": manifest["exports"]}]})
            configured = request(body={"tools_enabled": [TOOL]})
            binding(configured, old)
            send(request, session, 1)
            original = snapshot(request, session)
            ids_before = decoded_effects(original)
            need(len(ids_before) == 1, "did not record the first call")
            original_journal = journal.read_bytes()
            original_profile = config.read_bytes()
            try:
                request(body=replacement(new))
            except RuntimeError as error:
                need(str(error).startswith("HTTP 400: ") and
                     "component executable changed since package selection" in str(error), str(error))
            else:
                raise RuntimeError("stale executable selection accepted")
            need(config.read_bytes() == original_profile and journal.read_bytes() == original_journal,
                 "refused replacement changed profile/history")
            binding(request(), old)
            replaced = request(body=replacement(old))
            binding(replaced, new)
            for key in ("tools_enabled", "permission_mode", "model", "active_modules", "module_config"):
                need(replaced[key] == configured[key], f"replacement changed {key}")
            need(snapshot(request, session) == original and journal.read_bytes() == original_journal,
                 "replacement changed the conversation")

        # Stop the previous server before removing this script's private copy.
        # The published source ELF and new staged copy are untouched.
        old.unlink()
        need(not old.exists() and digest(new) == digest(worker), "old path still available")
        with server(command, env, workspace, session) as request:
            binding(request(), new)
            need(snapshot(request, session) == original, "cold start changed old history")
            send(request, session, 2)
            latest = snapshot(request, session)
            new_ids = decoded_effects(latest)
            need(len(new_ids) == 2 and new_ids[0] == ids_before[0] and new_ids[1] != ids_before[0],
                 "new path did not produce a fresh result")
            need(latest["source"]["session_id"] == original["source"]["session_id"]
                 and rows(latest)[:len(rows(original))] == rows(original), "old history or session ID changed")
            news = journal.read_bytes()
            disabled = request(body={"tools_enabled": []})
            binding(disabled, new, enabled=False)
            need(snapshot(request, session) == latest and journal.read_bytes() == news,
                 "disable changed history")
            send(request, session, 3, enabled=False)
            final_view = snapshot(request, session)
            need(decoded_effects(final_view) == new_ids and rows(final_view)[:len(rows(latest))] == rows(latest),
                 "disabled worker ran or old effects were lost")
        final_journal = journal.read_bytes()
        with server(command, env, workspace, session) as request:
            binding(request(), new, enabled=False)
            need(snapshot(request, session) == final_view, "disabled package made old result unreadable")
        need(journal.read_bytes() == final_journal, "cold read changed journal")
    need(all(digest(path) == pin for path, pin in pins.items()), "fixture input was modified")
    print(json.dumps({"core_sha256": CORE_SHA, "package_sha256": manifest["sha256"],
                      "stale_replacement": "rejected_before_profile_write",
                      "same_bytes_different_staged_path": True, "old_private_executable_removed": True,
                      "run_on_replacement_after_exit": True, "persisted_tool_effects": 2,
                      "explicit_disable": True, "old_results_readable_cold": True,
                      "permissions": "normal", "desktop_update_or_uninstall": False}, sort_keys=True))


if __name__ == "__main__":
    main()
