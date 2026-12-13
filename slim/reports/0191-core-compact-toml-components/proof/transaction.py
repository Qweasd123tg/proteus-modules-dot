"""ARCH38 supplementary native A/B. Run beside matrix.py or with its dir on PYTHONPATH.
Input paths are names to inspect, not commands to execute. No process launch by the profile.
"""
from copy import deepcopy
from pathlib import Path
from collections import Counter
from hashlib import sha256
import argparse, json, tempfile
import matrix as m
import bindings as b


def cases():
    sample = next(c for c in m.extra_cases() if c.name == "edge/root-map/replace")
    alias = sample.parse(sample.text)["components"]["pkg_alias"]
    alias.update(cwd=".", transport={"max_frame_bytes": 262144}, release_when_idle=True)
    other = b.descriptor("/fixture/other", ["other"])
    last = b.descriptor("/fixture/obsolete", ["obsolete"])
    # One package replace + removal on the same alias retains the tool export.
    # Another descriptor disappears and a new independent ID is added in the same save.
    for scope in ("root", "inline", "nested"):
        original = {"components": {"pkg_alias": alias, "v.я": other, "obsolete": last}}
        if scope == "root":
            source, sel = original, []
        else:
            source, sel = b.configure(b.role(deepcopy(original)), int(scope == "nested"))
        for shape in ("compact", "expanded", "json"):
            ext = "json" if shape == "json" else "toml"
            text = b.expanded(source) if shape == "expanded" else b.encode(source, ext)
            for op, reason in [
                ("triple", None), ("triple-keep-icon", None),
                ("stale", "component executable changed since package selection"),
                ("relative", "expected_executable must be absolute"),
                ("source-changed", "component command changed since package selection"),
                ("missing-export", "package does not declare component export"),
                ("missing-id", "unavailable or ambiguous"),
            ]:
                install = b.seed("fresh")
                install.update(command=["/fixture/fresh/true", "--new"], env_allowlist=["LANG"])
                replace = b.replace()
                replace["command"].append("--must-not-be-copied")
                if op != "triple-keep-icon":
                    replace["icon"] = "assets/updated.svg"
                existing = replace["replace"][0]
                if op == "stale": existing["expected_executable"] = "/usr/bin/false"
                if op == "relative": existing["expected_executable"] = "bin/true"
                if op == "source-changed": existing["command"] = "/fixture/old/true"
                if op == "missing-export": del replace["exports"]["tool"]
                drop = ["spare", "obsolete"]
                if op == "missing-id": drop.append("unknown")
                post = {"component_packages": [install, replace], "remove_model_connections":drop}
                yield (m.Case(f"atomic/{scope}/{shape}/{op}", ext, text, sel, post, reason is not None,
                              shape == "compact" and reason is None), reason)


def run(args):
    assert Path("/usr/bin/true").is_file() and Path("/usr/bin/false").is_file()
    rows = list(cases())
    assert len(rows) == len(set(c.name for c,_ in rows)) == 63
    result = Counter()
    digest = sha256()
    fields = ["command", "icon", "args", "cwd", "transport", "handshake_timeout_ms",
              "release_when_idle", "description", "env", "env_allowlist", "exports"]
    for i in range(0, len(rows), 21):
        part = rows[i:i+21]
        batch = [c for c,_ in part]
        with tempfile.TemporaryDirectory(dir=args.scratch.resolve(strict=True)) as tmp:
            sides = [m.batch(path.resolve(strict=True),batch,Path(tmp)/side)
                     for path,side in zip(args.pair,["before","after"],strict=True)]
            for (c,reason),a,z in zip(part,*sides,strict=True):
                m.compare(c,a,z)
                if reason:
                    assert reason in a[0]["proposal"]["error"], (c.name,a[0]["proposal"]["error"])
                    assert z[0]["child"] == z[0]["before"] and z[1] == c.text
                    result["rejected_unchanged"] += 1
                else:
                    raw = c.selected(c.parse(z[1]))
                    assert set(raw["components"]) == {"pkg_alias", "v.я", "model-fresh"}, c.name
                    assert raw["module_config"]["model"]["fresh"] == b.config("seed fresh")
                    for data in (raw,z[0]["child"]):
                        actual = data["components"]["pkg_alias"]
                        expected = m.expected(c)["pkg_alias"]
                        assert sorted(actual.keys()) == sorted(expected.keys()), (c.name, sorted(actual))
                        assert all(actual[k] == expected[k] for k in fields), c.name
                        assert set(actual["exports"]) == {"tool"}
                    result["fixed" if c.mismatch else "accepted_identical"] += 1
                digest.update((m.encode([c.name, a, z])+"\n").encode())
    assert result == Counter(fixed=6,accepted_identical=12,rejected_unchanged=45)
    return dict(checked=len(rows),outcomes=result,paired_sha256=digest.hexdigest(),
                binary_sha256=[m.digest(p.read_bytes()) for p in args.pair])


if __name__ == "__main__":
    if not __debug__: raise SystemExit("Assertions are required")
    parser = argparse.ArgumentParser()
    parser.add_argument("--pair",nargs=2,type=Path,required=True)
    parser.add_argument("--scratch",type=Path,required=True)
    print(json.dumps(run(parser.parse_args()),sort_keys=True,indent=2))
