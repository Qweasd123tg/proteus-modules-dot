"""True ordinary Core turn after explicit tool selection, never a direct tool endpoint."""
import argparse
import hashlib
import json
from pathlib import Path
import os
import subprocess
import sys
import tempfile
from urllib.parse import urlencode

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from package_check import ID, MODULE, TOOL, digest, need, validate
from registration_check import server


def snapshot(request, session):
    return request("/conversation?" + urlencode({"session_dir": str(session)}))


def invoke(request, session, use_geometry):
    tag = "enabled" if use_geometry else "disabled"
    answer = request("/send", {"id": "geometry-" + tag, "text": "geometry " + tag + " witness",
                               "session_dir": str(session)})
    need(answer.get("ok") is True, f"ordinary turn failed: {answer}")
    return answer["output"]["text"]


def tool_parts(messages, kind):
    return [part["payload"][kind] for msg in messages for part in msg["parts"]
            if kind in part["payload"]]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for a in ("package", "core", "core-source", "reference", "storage"):
        p.add_argument("--" + a, required=True, type=Path)
    a = p.parse_args()
    core = a.core.resolve(strict=True)
    reference = a.reference.resolve(strict=True)
    storage = a.storage.resolve(strict=True)
    manifest, worker = validate(a.package)
    fixture_deps = a.core_source.resolve(strict=True) / "examples/modules"
    helper = fixture_deps / "component_runtime.py"
    need(digest(helper) == "1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048",
         "unexpected Python fixture helper")
    executable_paths = [core, reference, storage, worker]
    binaries_before = {path.name: digest(path) for path in executable_paths}
    model = Path(__file__).resolve().with_name("model.py")
    with tempfile.TemporaryDirectory(prefix="p8-installed-geometry-") as temp:
        work = Path(temp)
        config = work / "profile.json"
        workshop = work / "workspace"
        workshop.mkdir()
        # Prepare an ordinary shell-less, no-MCP profile. The package is
        # deliberately absent here; only Core's package registration adds it.
        profile = {
            "active_provider": "geometry",
            "providers": {"geometry": {"provider": "geometry-model", "model": "local-fixture", "stream": False}},
            "modules": {"workflow": "coding.single_loop", "context": "simple",
                        "policy": "ask_write", "session_storage": "jsonl"},
            "agent_control": {"surface": "none"},
            "tools": {"enabled": []},
            "permissions": {"mode": "normal"},
            "components": {
                "reference": {"command": str(reference),
                              "exports": {"workflow": {"coding.single_loop": {}}, "context": {"simple": {}},
                                          "policy": {"ask_write": {}}}},
                "storage": {"command": str(storage), "exports": {"session_storage": {"jsonl": {}}}},
                "geometry-model": {"command": sys.executable, "args": ["-B", str(model), str(fixture_deps)],
                                   "exports": {"model": {"geometry-model": {}}}},
            },
            "event_log": {"path": str(work / "events.jsonl")},
        }
        config.write_text(json.dumps(profile))
        env = {k: str(work) for k in ("HOME", "PROTEUS_HOME", "PROTEUS_CONFIG_HOME", "XDG_STATE_HOME",
                                      "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "TMPDIR")}
        env.update(PATH=os.defpath, LANG="C")
        command = [str(core), "--config", str(config), "--cwd", str(workshop)]
        # Seed through ordinary CLI, not by fabricating storage or session IDs.
        seeded = subprocess.run(command + ["--new-session", "seed unrelated ordinary turn"], env=env,
                                cwd=workshop, stdin=subprocess.DEVNULL, capture_output=True,
                                text=True, timeout=25)
        need(seeded.returncode == 0 and "synthetic seed finished" in seeded.stdout,
             f"seed failed: {seeded.stdout[-1000:]} {seeded.stderr[-2000:]}")
        journal, = work.rglob("journal.jsonl")
        session = journal.parent
        seed_bytes = journal.read_bytes()
        with server(command, env, workshop, session) as request:
            before = request()
            need(before["permission_mode"] == "normal" and not before["tools_enabled"], "unexpected profile")
            registered = request(body={"component_packages": [{"id": ID, "command": [str(worker)],
                                                                "exports": manifest["exports"]}]})
            need(not registered["tools_enabled"] and registered["permission_mode"] == "normal",
                 "registration changed permissions/selection")
            need(journal.read_bytes() == seed_bytes, "registration wrote chat history")
            need(registered["model"] == before["model"] and before["model"] == "geometry",
                 "registration changed local model selection")
            need(invoke(request, session, False) == "disabled lookup not exposed", "disabled control failed")
            disabled = snapshot(request, session)
            seed_rows = disabled["conversation"]["messages"]
            need(not tool_parts(seed_rows, "ToolCall") and not tool_parts(seed_rows, "ToolResult"),
                 "disabled tool invoked")
            enabled = request(body={"tools_enabled": [TOOL]})
            proof, = [item for item in enabled["tools"] if item["name"] == TOOL]
            need(enabled["tools_enabled"] == [TOOL] and enabled["permission_mode"] == "normal"
                 and proof["enabled"] and proof["registered"] and proof["owner"]["component_id"] == ID
                 and proof["owner"]["module_id"] == MODULE, "wrong enabled tool binding")
            need(invoke(request, session, True) == 'native geometry result: {"area_mm2":187}',
                 "wrong final assistant result")
            after = snapshot(request, session)
            rows = after["conversation"]["messages"]
            need(after["source"]["session_id"] == disabled["source"]["session_id"] and rows[:len(seed_rows)] == seed_rows,
                 "old chat identity or history changed")
            tail = rows[len(seed_rows):]
            calls = tool_parts(tail, "ToolCall")
            results = tool_parts(tail, "ToolResult")
            need(len(calls) == len(results) == 1, "zero or duplicate native invocation")
            call = calls[0]["call"]
            result = results[0]["result"]
            need(call["name"] == TOOL and call["args"] == {"width_mm": 11, "height_mm": 17}
                 and result["call_id"] == call["id"] and result["ok"]
                 and json.loads(result["output"]) == {"area_mm2": 187}, "wrong recorded effect")
        journal_after = journal.read_bytes()
        need(journal_after.startswith(seed_bytes), "live turns did not preserve seeded journal prefix")
        with server(command, env, workshop, session) as request:
            reloaded = snapshot(request, session)
            need(reloaded == after, "new Core process lost or changed geometry history")
            need(request()["permission_mode"] == "normal", "persisted policy mode changed")
        need(journal.read_bytes() == journal_after, "cold read changed durable history")
    need({path.name: digest(path) for path in executable_paths} == binaries_before, "binary changed")
    print(json.dumps({"proof": "true Core package registration, explicit selection, ordinary /send",
                      "disabled_external_tool_not_exposed": True, "recorded_invocations": 1,
                      "returned": {"area_mm2": 187}, "cold_reopen": True, "permissions": "normal",
                      "desktop_installer": False, "binary_hashes": binaries_before}, sort_keys=True))


if __name__ == "__main__":
    main()
