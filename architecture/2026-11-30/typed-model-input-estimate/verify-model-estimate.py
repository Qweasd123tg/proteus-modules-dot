"""Compare the model workers using only local synthetic sizing requests."""
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

FEATURE = "model.input_estimate.v1"
FORMAT = "openai.responses.compaction.v1"
PART_ID = "00000000-0000-0000-0000-000000000005"
PART = {"part_id": PART_ID, "provenance": "compactor", "scope": "conversation",
        "payload": {"Opaque": {"format": FORMAT,
            "data": {"type": "compaction", "encrypted_content": "x" * 867}}}}


def worker(binary, workspace, implementation, allow):
    target = {"slot": "model", "module_id": "fixture"}
    initialize = {"jsonrpc": "2.0", "id": "h:1:0", "method": "initialize", "params": {
        "protocol_version": "v3", "component_id": "model-estimate-fixture",
        "exports": [{**target, "contract_version": "v14", "composition": "select_one",
                     "module_config": {"implementation": implementation},
                     "host_features": [FEATURE] if allow else []}]}}
    cases = [([PART], {"parts": [{"part_id": PART_ID, "tokens": 0}]})]
    if allow and implementation == "openai":
        large = copy.deepcopy(PART)
        large["payload"]["Opaque"]["data"]["encrypted_content"] = "é\\" * (1 << 17)
        size = (3 * (1 << 17)) * 3 // 4
        cases.append(([large], {"parts": [{"part_id": PART_ID, "tokens": (size - 650 + 3)//4}]}))
        foreign = copy.deepcopy(PART)
        foreign["payload"]["Opaque"]["format"] = "fixture.opaque"
        cases.append(([foreign], {"parts": []}))
        bad = copy.deepcopy(PART)
        bad["payload"]["Opaque"]["data"]["encrypted_content"] = 17
        cases.append(([bad], "requires non-empty encrypted_content"))
        cases.append(([PART, PART], "unique canonical opaque parts"))
    elif not allow:
        cases = [([PART], "not negotiated")]
    else:
        cases = [([PART], None)]

    frames = [initialize]
    for i, (parts, _) in enumerate(cases, 1):
        ident = f"h:1:{i}"
        frames.append({"jsonrpc": "2.0", "id": ident, "method": "estimate_input", "params": {
            "export": target,
            "lineage": {"root_invocation_id": ident, "parent_invocation_id": None, "depth": 0},
            "params": {"model": {"provider": "fixture", "model": "inert"}, "parts": parts}}})
    # Restrict the child to an empty profile and no inherited provider secrets.
    env = {"PATH": os.defpath, "HOME": workspace, "XDG_CONFIG_HOME": workspace}
    with subprocess.Popen([binary], cwd=workspace, env=env, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as child:
        responses = []
        for sent in frames:
            child.stdin.write(json.dumps(sent, ensure_ascii=False) + "\n")
            child.stdin.flush()
            received = child.stdout.readline()
            if not received:
                raise AssertionError(child.stderr.read())
            responses.append(received)
        child.stdin.close()
        assert child.wait(timeout=10) == 0, child.stderr.read()
    parsed = [json.loads(response) for response in responses]
    assert parsed[0]["result"]["exports"][0]["module_id"] == target["module_id"], parsed[0]
    for response, (_, expected) in zip(parsed[1:], cases):
        if isinstance(expected, str):
            assert expected in response["error"]["message"], response
        else:
            assert response["result"] == expected, response
    return responses


def run(binary, workspace):
    return [frame for implementation, allow in (("openai", True), ("openai", False), ("fake", True))
            for frame in worker(str(binary), workspace, implementation, allow)]


if __name__ == "__main__":
    binaries = [Path(path).resolve() for path in sys.argv[1:]]
    with tempfile.TemporaryDirectory(prefix="proteus-opaque-estimate-") as tmp:
        runs = [run(binary, tmp) for binary in binaries]
    assert runs and all(frames == runs[0] for frames in runs)
    print(f"{len(runs)} worker build(s), {len(runs[0])} exact response frames each")
