"""Compact component descriptors: fixtures/validators for config_builder::tests::arch34.

No provider, tool, server or MCP is run. Default mode only constructs inputs in RAM
and checks stored witnesses. --pair explicitly runs the two selected test harnesses.
"""
from collections import Counter
from copy import deepcopy
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path
import argparse
import json
import os
import subprocess
import tempfile
import tomllib

import bindings as b
import root_cases

HERE = Path(__file__).resolve().parent
RED = HERE / "red"
TEST = "app_server::config_builder::tests::arch34::arch34_writer_matrix"
MARK = "# keep this neighboring field"
COMMENT = "# unchanged component"
COMMAND = "/usr/bin/true"  # canonicalization fixture in the legacy replacement request only


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def digest(data):
    return sha256(data).hexdigest()


def read_json(name):
    return json.loads((RED / name).read_text())


@dataclass
class Case:
    name: str
    ext: str
    text: str
    selector: list
    post: dict
    reject: bool
    mismatch: bool
    extra: dict = field(default_factory=dict)
    check_slot: bool = False
    slot: dict | None = None

    def parse(self, text):
        return (tomllib.loads if self.ext == "toml" else json.loads)(text)

    def selected(self, doc):
        return b.item(doc, self.selector)


def legacy():
    old = os.environ.get("WIDE")
    try:
        for wide in ("0", "1"):
            os.environ["WIDE"] = wide
            for tag, doc, sel, post, owned in b.cases():
                ext, _, style, action = tag.split("/")
                group = "compact" if wide == "0" else "expanded" if ext == "toml" else "json"
                would_drop = action in {"seed", "no-seed", "both", "priority",
                                        "seed-then-empty", "replace"}
                would_drop |= action == "remove" and style != "sole"
                yield Case(group + "/" + tag, ext, b.form(doc, ext), sel, post,
                           action.startswith("bad-"), group == "compact" and would_drop,
                           check_slot=True, slot=owned)
    finally:
        if old is None:
            os.environ.pop("WIDE", None)
        else:
            os.environ["WIDE"] = old
    for tag, doc, post, extra in root_cases.cases():
        ext, scope, action = tag.split("/")
        reject = action == "invalid" or (scope == "include" and action == "delete")
        mismatch = ext == "toml" and scope != "include" and action == "seed"
        yield Case("root/" + tag, ext, b.encode(doc, ext), [], post, reject, mismatch, extra)


def extra_cases():
    body = (RED / "input.toml").read_text()
    req = read_json("request.json")
    yield Case("edge/stored", "toml", body, ["fixed"], req, False, True)
    # Seed with params. Replace on a compound alias carrying per-export launch details.
    install = b.seed("fresh")
    install.update(command=["/fixture/new/true", "--demo", "две строки"],
                   icon="assets/item.svg", env_allowlist=["LANG"])
    add = {"component_packages": [install]}
    repl = b.replace()
    repl["icon"] = "assets/updated.svg"
    replace = {"component_packages": [repl]}
    remove = {"remove_model_connections": ["spare"]}
    desc = {
        "command": COMMAND, "args": ["--keep"], "description": "retain alias data",
        "env_allowlist": ["LANG"], "env": {"FIXTURE": "demo"},
        "handshake_timeout_ms": 4321, "icon": "assets/original.svg",
        "exports": {"model": {"spare": {"timeout_ms": 1234}},
                    "tool": {"read_file": {"timeout_ms": 4321, "description": "keep tool"}}},
    }
    neighbor = b.descriptor("/fixture/inert", ["untouched"])
    table = {"do.not.touch": neighbor, "pkg_alias": desc}
    start = 'runtime = {model_timeout_ms = 44444}  ' + MARK + '\n'
    compact = "components = " + b.toml(table) + "\n"
    expanded = b.expanded({"components": table}).replace(
        '["components"."do.not.touch"]', COMMENT + '\n["components"."do.not.touch"]')
    role = '[[agent_control.roles]]\nname = "fixed"\ndescription = "child"\n'
    sibling = '[[agent_control.roles]]\nname = "other"\ndescription = "sibling"\nconfig = {}\n'
    for label, raw, selected, is_compact in [
        ("root-map", compact, [], True),
        ("root-expanded", expanded, [], False),
        ("mixed", role + "[agent_control.roles.config]\n" + compact + sibling, ["fixed"], True),
        ("role-inline", role + "config = " + b.toml({"components": table}) + "\n" + sibling,
         ["fixed"], True),
    ]:
        for op, post in [("register", add), ("replace", replace), ("shared", remove),
                         ("both", {**add, **remove}), ("noop", {})]:
            yield Case(f"edge/{label}/{op}", "toml", start + raw, selected, post,
                       False, is_compact and op != "noop")
    for scope, header, sel in [("root", "", []), ("role", role + "[agent_control.roles.config]\n", ["fixed"])]:
        for label, raw, mismatch in [("missing", "", False), ("empty", "components = {}\n", True)]:
            yield Case(f"edge/{scope}/{label}", "toml", start + header + raw,
                       sel, add, False, mismatch)
        single = {"pkg_alias": b.descriptor("/fixture/old", ["spare"])}
        raw = start + header + "components = " + b.toml(single) + "\n"
        for label, post in [("sole-delete", remove),
                            ("delete-then-add", {**remove, "component_packages": [dict(install, id="z.new")]}),
                            ("add-then-delete", {**remove, "component_packages": [dict(install, id="a.new")]})]:
            yield Case(f"edge/{scope}/{label}", "toml", raw, sel, post, False,
                       label != "sole-delete")


def expected(c):
    """Compute authored descriptors independently of the runtime proposal."""
    wanted = deepcopy(c.selected(c.parse(c.text)).get("components", {}))
    for p in c.post.get("component_packages", []):
        if p.get("replace"):
            for alias in p["replace"]:
                desc = wanted[alias["id"]]
                desc["command"] = p["command"][0]
                if "icon" in p:
                    desc["icon"] = p["icon"]
        else:
            wanted[p["id"]] = {
                "command": p["command"][0], "args": p["command"][1:],
                "env_allowlist": p.get("env_allowlist", []), "icon": p.get("icon"),
                "exports": {kind: {item: {} for item in ids} for kind, ids in p["exports"].items()},
            }
    for key in c.post.get("remove_model_connections", []):
        owner, = [k for k, desc in wanted.items() if key in desc["exports"].get("model", {})]
        slots = wanted[owner]["exports"]
        del slots["model"][key]
        if not slots["model"]:
            del slots["model"]
        if not slots:
            del wanted[owner]
    return wanted


def canonical(entries):
    # serde emits defaults in JSON and omits absent fields in TOML. Do not
    # project to command/exports alone: compare descriptions, per-export
    # metadata, icons, args, environment settings and all other payload too.
    out = deepcopy(entries)
    for desc in out.values():
        for k, v in dict(args=[], cwd=None, env_allowlist=[], env={}, icon=None,
                         handshake_timeout_ms=None, description=None).items():
            desc.setdefault(k, v)
        for ids in desc["exports"].values():
            for spec in ids.values():
                spec.setdefault("description", None)
                spec.setdefault("timeout_ms", None)
    return out


def strip_components(c, doc):
    value = deepcopy(doc)
    c.selected(value).pop("components", None)
    return value


def assert_side(c, side, row, text):
    assert row["case"] == c.name and "error" not in row["before"], (c.name, side, "initial load")
    assert row["same_bytes"] == (text == c.text), (c.name, side, "byte flag")
    reject = "error" in row["proposal"]
    assert reject == c.reject, (c.name, side, "unexpected save result", row["proposal"].get("error"))
    if reject:
        assert row["same_bytes"], (c.name, side, "rejected write")
        return
    for key in ("root", "child"):
        assert "error" not in row[key], (c.name, side, key, row[key].get("error"))
    for marker in (MARK, COMMENT):
        if marker in c.text:
            assert marker in text, (c.name, side, marker)
    source = c.parse(text)
    actual = c.selected(source)
    initial = c.parse(c.text)
    if c.selector:
        # Other roles and ancestor documents must remain semantically intact.
        tmp = deepcopy(source)
        entry = next(r for r in b.item(tmp, c.selector[:-1])["agent_control"]["roles"]
                     if r["name"] == c.selector[-1])
        original = next(r for r in b.item(initial, c.selector[:-1])["agent_control"]["roles"]
                        if r["name"] == c.selector[-1])
        entry["config"] = original["config"]
        if "model" in c.post and "model" in original:
            entry["model"] = original["model"]
        assert tmp == initial, (c.name, side, "parent or neighbor changed")
    if c.check_slot:
        assert actual["module_config"].get("model") == c.slot, (c.name, side, "owned slot")
        inherited = c.slot if "/switch/" in c.name else {**b.P, **(c.slot or {})}
        assert row["child"]["module_config"].get("model") == inherited, (c.name, side, "effective slot")
    target = canonical(expected(c))
    proposed = canonical(row["proposal"]["components"])
    assert all(proposed.get(k) == v for k, v in target.items()), (c.name, side, "wrong proposal")
    bad_on_disk = canonical(actual.get("components", {})) != target
    bad_on_reload = row["child"]["components"] != row["proposal"]["components"]
    red = side == "before" and c.mismatch
    assert bad_on_disk == red, (c.name, side, "authored components")
    assert bad_on_reload == red, (c.name, side, "reloaded components")


def compare(c, old, new):
    a, x = old
    b_row, y = new
    assert_side(c, "before", a, x)
    assert_side(c, "after", b_row, y)
    assert a["before"] == b_row["before"] and a["proposal"] == b_row["proposal"], (c.name, "admission")
    if not c.mismatch:
        assert old == new, (c.name, "unintended difference")
        return
    assert x != y and strip_components(c, c.parse(x)) == strip_components(c, c.parse(y)), (c.name, "unrelated edits")
    for key in ("root", "child"):
        assert {k:v for k,v in a[key].items() if k != "components"} == {
            k:v for k,v in b_row[key].items() if k != "components"
        }, (c.name, "changed non-component runtime state")


def plan(cases):
    # Python-only test: do not touch worktrees or run the native executable.
    assert len(cases) == len({c.name for c in cases})
    hashes = sha256()
    counts = {}
    for c in cases:
        group = c.name.split("/")[0]
        totals = counts.setdefault(group, Counter(total=0, accepted=0, rejected=0, expected_old_mismatch=0))
        totals["total"] += 1
        totals["rejected" if c.reject else "accepted"] += 1
        totals["expected_old_mismatch"] += int(c.mismatch)
        assert not (c.reject and c.mismatch)
        c.selected(c.parse(c.text))
        for data in c.extra.values():
            c.parse(data)
        if not c.reject:
            canonical(expected(c))
        hashes.update((encode(vars(c)) + "\n").encode())
    assert set(counts) == {"compact","expanded","json","root","edge"}
    published = read_json("model-slot.json")
    allowed = published["compact_toml"]["green3"]["counts"]
    assert counts["compact"] == Counter(total=allowed["toml"],accepted=allowed["accepted"],
                                        rejected=allowed["rejected"],expected_old_mismatch=allowed["lost_package"])
    wide = published["json_and_expanded_toml"]["green3"]["counts"]
    assert counts["expanded"] + counts["json"] == Counter(
        total=wide["toml"]+wide["json"], accepted=wide["accepted"], rejected=wide["rejected"])
    roots = read_json("root-cases.json")
    assert counts["root"] == Counter(total=roots["cases"],accepted=roots["accepted"],
                                     rejected=roots["rejected_unchanged"],expected_old_mismatch=2)
    assert counts["edge"] == Counter(total=31, accepted=31, expected_old_mismatch=19)
    old = (RED / "green3.toml").read_bytes()
    assert old == (RED / "red.toml").read_bytes()
    assert digest(old) == "45943b610496347a262a307f9916c2027f9f2bb1f45f4510321423c24fdaee52"
    example = next(c for c in cases if c.name == "edge/stored")
    doc = example.parse(old.decode())
    child = example.selected(doc)
    assert set(child["components"]) == {"existing"} and "fresh" in child["module_config"]["model"]
    assert set(expected(example)) == {"existing","model-fresh"}
    assert digest((HERE / "roundtrip.rs").read_bytes()) == "7f8c67fde92eb33fff70566c169cf7c6e540c2e707151da9c1a9942bab5dcc24"
    return {"input_sha256": hashes.hexdigest(), "cases":len(cases), "groups":counts}


def batch(executable, cases, path):
    path.mkdir()
    records = []
    for i,c in enumerate(cases):
        base = path / str(i)
        base.mkdir()
        target = base / ("input." + c.ext)
        target.write_text(c.text)
        target.chmod(0o640)
        for name,text in c.extra.items():
            (base / name).write_text(text)
        if c.selector and any(p.get("replace") for p in c.post.get("component_packages", [])):
            pointer = "".join("/" + k.replace("~","~0").replace("/","~1") for k in c.selector)
            Path(str(target) + "#agent=" + pointer).parent.mkdir(parents=True,exist_ok=True)
        records.append(dict(case=c.name,file=str(target.relative_to(path)),selector=c.selector,post=c.post))
    (path / "cases.jsonl").write_text("".join(encode(r)+"\n" for r in records))
    home = path / "home"
    home.mkdir()
    env = {"PATH":"/usr/bin:/bin", "LANG":"C.UTF-8", "HOME":str(home),
           "PROTEUS_HOME":str(home/".proteus"), "TMPDIR":str(home), "ARCH34_LAB":str(path)}
    completed = subprocess.run([str(executable),"--exact",TEST,"--test-threads=1"],env=env,
                               cwd=path, timeout=90, check=True, stdout=subprocess.PIPE, text=True)
    assert "1 passed; 0 failed" in completed.stdout, "wrong test filter"
    lines = (path/"results.jsonl").read_text().splitlines()
    assert len(lines) == len(records)
    assert not list(path.rglob(".config-builder-*.tmp"))
    out = []
    for c,record,line in zip(cases,records,lines,strict=True):
        target = path / record["file"]
        assert target.stat().st_mode & 0o777 == 0o640, c.name
        for name,original in c.extra.items():
            assert (target.parent/name).read_text() == original, c.name
        out.append((json.loads(line),target.read_text()))
    return out


def native(pair, cases, scratch):
    old,new = [Path(x).resolve(strict=True) for x in pair]
    assert old != new and os.access(old, os.X_OK) and os.access(new, os.X_OK)
    assert Path(COMMAND).is_file(), "legacy alias canonicalization control requires /usr/bin/true"
    done = Counter()
    witness = sha256()
    for i in range(0,len(cases),32):
        part = cases[i:i+32]
        with tempfile.TemporaryDirectory(dir=scratch) as folder:
            a = batch(old,part,Path(folder)/"before")
            b_rows = batch(new,part,Path(folder)/"after")
            for c,x,y in zip(part,a,b_rows,strict=True):
                compare(c,x,y)
                key = "rejected_unchanged" if c.reject else "fixed" if c.mismatch else "accepted_identical"
                done[key] += 1
                witness.update((encode([c.name,x,y])+"\n").encode())
    return {"checked":sum(done.values()),"outcomes":done,"paired_sha256":witness.hexdigest(),
            "binary_sha256":[digest(x.read_bytes()) for x in (old,new)]}


def main():
    if not __debug__:
        raise SystemExit("Assertions are required; do not use -O")
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="No native execution")
    mode.add_argument("--pair", nargs=2, metavar=("BASE_TEST_BIN","PATCHED_TEST_BIN"))
    parser.add_argument("--scratch", type=Path)
    args = parser.parse_args()
    cases = [*legacy(), *extra_cases()]
    result = {"fixtures":plan(cases), "native":"NOT RUN"}
    if args.pair:
        if args.scratch is None:
            parser.error("--pair requires an existing disposable --scratch directory")
        result["native"] = native(args.pair, cases, args.scratch.resolve(strict=True))
    print(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2))


if __name__ == "__main__":
    main()

