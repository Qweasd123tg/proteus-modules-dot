#!/usr/bin/env python3
"""Native test-host binding: two fixed registrations, both stores, cold reads."""
import argparse, hashlib, json, runpy, subprocess, tempfile, sys
from pathlib import Path


def case(writer, reader, store, scratch, fmt):
    with tempfile.TemporaryDirectory(prefix="owner-", dir=scratch) as tmp:
        root = Path(tmp) / "state"
        root.mkdir(mode=0o700)
        def physical():
            paths = {}
            for p in sorted(root.rglob("*")):
                if p.is_symlink(): v = {"symlink": True}
                elif p.is_dir(): v = {"directory": True}
                elif p.is_file():
                    data = p.read_bytes()
                    v = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
                else: v = {"unknown_type": True}
                paths[str(p.relative_to(root))] = v
            return paths
        def call(binary, *args):
            previous = physical()
            result = subprocess.run([binary, *args], cwd=tmp, capture_output=True,
                stdin=subprocess.DEVNULL, timeout=20, env={"PATH":"/usr/bin:/bin","HOME":tmp,"TMPDIR":tmp,"LC_ALL":"C"})
            check(len(result.stdout)+len(result.stderr) < 16384, "unexpected output")
            now = physical()
            print(json.dumps({"format":fmt, "role":"writer" if binary==writer else "reader",
                  "op":str(args[0]), "request_tail":list(map(str,args[4:])) if str(args[0]).startswith("owner-") else ["historical-operator-reader"],
                  "status":result.returncode,"changed":{k:{"before":previous.get(k),"after":now.get(k)}
                        for k in sorted(previous.keys()|now.keys()) if previous.get(k)!=now.get(k)}}),file=sys.stderr,flush=True)
            return result
        def invoke(binary, op, *params, selected=fmt):
            return call(binary, op, root, store, selected, *params)
        def denied(result):
            check(result.returncode != 0 and not result.stdout, result.stdout + result.stderr)
        def success(result):
            check(result.returncode == 0, result.stderr)
            return json.loads(result.stdout)
        def snapshot():
            return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in root.rglob("*") if p.is_file()}
        data = '{"values":[-12,7,7]}'
        denied(invoke(writer, "owner-a-start", "one", '{"values":[4],"scope":"other"}'))
        denied(invoke(writer, "owner-a-start", "one", '{"values":[]}'))
        denied(invoke(writer, "owner-a-start", "..:bad", data))
        check(not list(root.iterdir()), "invalid request reserved a store")
        start = success(invoke(writer, "owner-a-start", "one", data))
        check(set(start) == {"execution_id","contract","receipt","artifact"}, start)
        check(start["contract"] == "aggregate/v1" and start["receipt"]["sequence"] == 2, start)
        check(start["receipt"]["accepted"]["result"] == {"count":3,"sum":2,"min":-12,"max":7}, start)
        check(bytes.fromhex(start["artifact"]["data_hex"]).startswith(b"P6AGGR1\0"), start)
        id_ = start["execution_id"]
        before = snapshot()
        # Cold reader has no compute fixtures. Idempotent delivery also must not dispatch.
        cold = success(invoke(reader, "owner-a-result", id_))
        check(cold == start and success(invoke(reader, "owner-a-start", "one", data)) == start, "cold mismatch")
        denied(invoke(reader, "owner-a-start", "one", '{"values":[0]}'))
        denied(invoke(reader, "owner-b-result", id_))
        denied(invoke(reader, "owner-a-result", id_, "spoofed-owner"))
        denied(invoke(reader, "owner-a-result", "00000000-0000-0000-0000-000000000003"))
        denied(invoke(reader, "owner-a-result", id_, selected="jsonl-execution-log" if fmt.startswith("sqlite") else "sqlite-execution-log"))
        denied(call(reader, "--root", root, "--store-worker", store, "--store-format", fmt,
                    "--result-scope", "00000000-0000-0000-0000-000000000001", "show-execution", "--execution-id", id_))
        check(before == snapshot() and len(list(root.iterdir())) == 1, "rejected access or read changed state")
        return {"format":fmt,"cold_match":True,"duplicate_without_compute":True,"foreign_and_legacy_denied":True,
                "malformed_input_rejected_before_reservation":True,"identical_final_record_bytes":True}

if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for field in ("writer","reader","store","scratch"): p.add_argument("--"+field, type=Path, required=True)
    for field in ("lab-sha256","store-sha256"): p.add_argument("--"+field, required=True)
    p.add_argument("--source-tree", type=Path, required=True,
                   help="exact patched source tree 75965726 (trusted fixture verifier)")
    a=p.parse_args()
    base = runpy.run_path(str(a.source_tree.resolve(strict=True) / "scripts/verify-lab-result-artifact.py"))
    check, native_elf, FIXTURES = (base[k] for k in ("check", "native_elf", "FIXTURES"))
    w,r,s=(native_elf(a.writer,a.lab_sha256),native_elf(a.reader,a.lab_sha256),native_elf(a.store,a.store_sha256))
    check(w.parent!=r.parent and all((w.parent/f).is_file() for f in FIXTURES), "writer fixtures missing")
    check(all(not (r.parent/f).exists() and not (r.parent/f).is_symlink() for f in FIXTURES),"reader contains compute")
    results=[]
    for fmt in ("sqlite-execution-log","jsonl-execution-log"):
        try: results.append(case(w,r,s,a.scratch.resolve(strict=True),fmt))
        except Exception as e: results.append({"format":fmt,"cold_match":False,"error":str(e)})
    print(json.dumps(results,indent=2))
    if any(not r.get("cold_match") for r in results): raise SystemExit(1)
