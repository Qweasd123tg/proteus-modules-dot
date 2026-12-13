"""File-only ARCH41 preflight. No client, server, launcher, RPC or Core invocation."""
from collections import Counter
from copy import deepcopy
from dataclasses import asdict, dataclass
from hashlib import sha256
from pathlib import Path
import json
import tomllib

FIX = Path(__file__).resolve().parent / "fixtures"
PRIMARY = ("compact", "expanded", "expanded-inline-list", "control")
OPS = ("unchanged", "other-field", "reverse", "second", "edit", "clear", "fill")
BASE = json.loads((FIX / "control.json").read_text())
PRIMARY_ENTRIES = BASE["tools"]["mcp_servers"]
OWNER = {"inactive": {"component_id": "file-only", "module_id": "offline"}}
NEIGHBOR = {"tools": {"enabled": []}, "runtime": {"model_timeout_ms": 33333}}
SELECT = ((), ("fixed",), ("upper/~я", "fixed"))


def encode(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def checked(entries):
    assert type(entries) is list
    for entry in entries:
        assert entry["enabled"] is False and entry["command"] == "/dev/null"
        assert not entry.get("args") and not entry.get("env") and not entry.get("env_allowlist")
    return entries


def normalize(entries):
    """JSON output can contain null optionals that do not exist in TOML."""
    defaults = dict(cwd=None, args=[], env_allowlist=[], env={}, protocol_version="2025-11-25",
                    safety="RunsCommands", supports_parallel_tool_calls=False, timeout_ms=None,
                    max_response_bytes=None, metadata=None)
    return [{**defaults, **row} for row in checked(entries)]


def inline(obj):
    if isinstance(obj, dict):
        return "{ " + ", ".join(encode(k) + " = " + inline(v) for k,v in obj.items()) + " }"
    if isinstance(obj, list):
        return "[" + ", ".join(map(inline, obj)) + "]"
    assert obj is not None
    return encode(obj)


def role(name, config):
    return {"name": name, "description": "file-only", "config": config}


def wrap(leaf, path):
    for name in reversed(path):
        leaf = {"tools": {"enabled": []},
                "agent_control": {"roles": [role(name, leaf), role("sibling", NEIGHBOR)]}}
    return leaf


def selected(doc, path):
    for name in path:
        row, = (r for r in doc["agent_control"]["roles"] if r["name"] == name)
        doc = row["config"]
    return doc


def nest(body, path):
    if not path:
        return body
    parents, lines = [], []
    prefix = ""
    for name in path:
        loc = prefix + "agent_control.roles"
        parents.append(loc)
        lines += ["tools = { enabled = [] }", "[[" + loc + "]]", "name = " + encode(name),
                  'description = "file-only"', "[" + loc + ".config]"]
        prefix = loc + ".config."
    lines.append(body.replace("[tools]", "[" + prefix + "tools]")
                 .replace("[[tools.mcp_servers]]", "[[" + prefix + "tools.mcp_servers]]"))
    for loc in reversed(parents):
        lines += ["[[" + loc + "]]", 'name = "sibling"', 'description = "file-only"',
                  "config = " + inline(NEIGHBOR)]
    return "\n".join(lines) + "\n"


def parse(ext, text):
    return (tomllib.loads if ext == "toml" else json.loads)(text)


def template(shape, path, fill):
    """No serialized input or output here is a request; all are synthetic file contents."""
    leaf = deepcopy(BASE)
    if fill:
        leaf["tools"]["mcp_servers"] = []
    if shape == "control":
        return "json", encode(wrap(leaf, path)) + "\n"
    if shape in PRIMARY:
        raw = (FIX / (shape + ".toml")).read_text()
        assert tomllib.loads(raw) == BASE
        if fill:
            if shape == "expanded":
                # Zero [[rows]] is an omitted field. Raw absence is different from [].
                raw = raw.split("[[tools.mcp_servers]]")[0]
                del leaf["tools"]["mcp_servers"]
            else:
                raw = raw[:raw.index("mcp_servers = ")] + "mcp_servers = []"
                raw += " } # keep inline tools\nruntime = { model_timeout_ms = 44444 } # keep neighbor\n" if shape == "compact" else "\n"
    elif shape == "missing":
        del leaf["tools"]
        raw = "runtime = { model_timeout_ms = 44444 } # keep neighbor\n"
    elif shape == "dotted":
        raw = ("tools.enabled = []\ntools.owners = {}\ntools.mcp_servers = "
               + inline(leaf["tools"]["mcp_servers"])
               + "\nruntime = { model_timeout_ms = 44444 } # keep neighbor\n")
    elif shape == "owner":
        leaf["tools"]["owners"] = deepcopy(OWNER)
        raw = "tools = " + inline(leaf["tools"]) + "\nruntime = { model_timeout_ms = 44444 } # keep neighbor\n"
    elif shape == "shell":
        del leaf["tools"]["mcp_servers"]
        raw = "tools = { enabled = [], owners = {} } # keep inline tools\nruntime = { model_timeout_ms = 44444 } # keep neighbor\n"
        if path:
            raw = "tools = { enabled = [] }\nagent_control = " + inline(wrap(leaf,path)["agent_control"]) + "\n"
            assert tomllib.loads(raw) == wrap(leaf, path)
            return "toml", raw
    else:
        raise AssertionError(shape)
    text = nest(raw, path)
    assert tomllib.loads(text) == wrap(leaf,path), (shape,path)
    return "toml", text


@dataclass
class Example:
    name: str
    ext: str
    text: str
    path: tuple
    operation: str
    expected: list
    disabled_skills: list
    predicts_base_loss: bool

    def load(self, text):
        return selected(parse(self.ext,text),self.path)


def examples():
    for depth,path in enumerate(SELECT):
        for shape in (*PRIMARY,"missing","dotted","owner","shell"):
            ops = OPS if shape in PRIMARY else (("fill",) if shape in ("missing","shell") else ("unchanged",))
            for op in ops:
                ext,text = template(shape,path,op=="fill")
                outcome = deepcopy(PRIMARY_ENTRIES)
                if op == "reverse": outcome.reverse()
                if op == "second": outcome = outcome[1:]
                if op == "edit":
                    outcome[1]["timeout_ms"] = 9911
                    outcome[0]["metadata"]["detail"]["note"] = "новая метка"
                if op == "clear": outcome.clear()
                disabled = ["fixture-disabled"] if op == "other-field" else []
                loss = bool(outcome) and shape in ("compact","owner","shell")
                yield Example(f"{shape}/{depth}/{op}", ext, text, path, op,
                              checked(outcome), disabled, loss)


def check_document(case, doc, reloaded, missing=False):
    """Validate parsed output + separately decoded list. No runtime invocation."""
    original = parse(case.ext,case.text)
    target = selected(doc, case.path)
    source = selected(original, case.path)
    assert target["runtime"] == source["runtime"]
    tools = target["tools"]
    assert tools["enabled"] == []
    if "owners" in source.get("tools",{}):
        assert tools["owners"] == source["tools"]["owners"]
    assert target["addons"]["disabled_skills"] == case.disabled_skills
    if missing:
        assert case.predicts_base_loss and "mcp_servers" not in tools and reloaded == []
    else:
        assert encode(normalize(tools["mcp_servers"])) == encode(normalize(case.expected))
        assert encode(normalize(reloaded)) == encode(normalize(case.expected))
    if case.path:
        parent = deepcopy(doc)
        child = selected(parent,case.path)
        child.clear()
        child.update(source)
        assert original == parent


def compare(case, baseline, changed):
    """Each side is (serialized_file_text, decoded_mcp_servers_after_in_process_reload)."""
    for (text,loaded),loss in ((baseline,case.predicts_base_loss),(changed,False)):
        doc = parse(case.ext,text)
        check_document(case,doc,loaded,missing=loss)
        for marker in ("# keep neighbor","# keep inline tools","# keep tools header"):
            if marker in case.text: assert marker in text
    if case.predicts_base_loss:
        corrected = parse(case.ext,changed[0])
        del selected(corrected,case.path)["tools"]["mcp_servers"]
        assert corrected == parse(case.ext,baseline[0])
    else:
        assert baseline == changed


def self_check(cases):
    """Check observer against artificial objects only, NOT a Rust writer."""
    for c in cases:
        expected = parse(c.ext,c.text)
        child = selected(expected,c.path)
        child.setdefault("tools",{"enabled":[]})["mcp_servers"] = deepcopy(c.expected)
        child["addons"] = {"disabled_skills": c.disabled_skills}
        check_document(c,expected,c.expected)
        if c.predicts_base_loss:
            del child["tools"]["mcp_servers"]
            check_document(c,expected,[],missing=True)
    case = next(c for c in cases if c.name=="compact/2/unchanged")
    def check(fault):
        doc = parse(case.ext,case.text)
        target = selected(doc,case.path)
        target["addons"]={"disabled_skills":[]}
        entries = target["tools"]["mcp_servers"]
        decoded = deepcopy(entries)
        if fault == "dropped": del target["tools"]["mcp_servers"]
        if fault == "lost-after-read": decoded.clear()
        if fault == "order": entries.reverse()
        if fault == "missing-disabled-flag": del entries[0]["enabled"]
        if fault == "wrong-metadata": entries[0]["metadata"]["detail"]["order"].reverse()
        if fault == "wrong-owner": del target["tools"]["owners"]
        if fault == "sibling": doc["agent_control"]["roles"][1]["description"]="changed"
        if fault == "dropped-other-field": target["addons"]["disabled_skills"].append("x")
        if fault == "timeout": decoded[0]["timeout_ms"]+=1
        try: check_document(case,doc,decoded)
        except (AssertionError,KeyError): return fault
        raise AssertionError("unnoticed: "+fault)
    return list(map(check,["dropped","lost-after-read","order","missing-disabled-flag","wrong-metadata",
                           "wrong-owner","sibling","dropped-other-field","timeout"]))


def preflight():
    cases=list(examples())
    assert len(cases)==len({c.name for c in cases})==96
    totals = Counter()
    corpus = sha256()
    operations = set()
    for c in cases:
        initial = c.load(c.text)
        assert initial.get("tools",{}).get("enabled",[]) == []
        assert checked(initial.get("tools",{}).get("mcp_servers",[])) == ([] if c.operation=="fill" else PRIMARY_ENTRIES)
        signature = encode([c.ext,c.path,initial,c.text,c.expected,c.disabled_skills])
        assert signature not in operations, c.name
        operations.add(signature)
        group = "primary" if c.name.split("/")[0] in PRIMARY else "boundary"
        totals[group]+=1
        totals[group+"_predicted_loss"]+=int(c.predicts_base_loss)
        corpus.update((encode(asdict(c))+"\n").encode())
    assert totals == dict(primary=84,primary_predicted_loss=18,boundary=12,boundary_predicted_loss=6)
    return dict(scope="Python file fixture generator only; no Rust build or execution",
                cases=len(cases),inputs_sha256=corpus.hexdigest(),counts=totals,
                rejected_artificial_predicate_faults=self_check(cases))


if __name__ == "__main__":
    if not __debug__: raise SystemExit("Do not use -O; this check requires assertions")
    print(json.dumps(preflight(),indent=2,sort_keys=True))
