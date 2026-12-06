"""Offline PR10d image-bundle check; pins synthetic donors only. Run with python -B.

No live user data. Producer reads a disposable staging copy with its canonical
files read-only; the original journal and blobs are masked. Cold native
reader sees its binary, Linux system runtime and relocated read-only bundle.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

VERIFIER = "04ddd68dbf9f8c43649749bc32526339e92dd9ba553418979e6e7c9fc97f198f"
FIXTURE = "850ec8e9ead1a9f6af042d8b427d18e7ea57d355b884c692a454253c46a73170"
WORKER = "0e7f508f3695a9c76d10da707ffa7d3520aa563910214ec09d8fbe4fae029686"
CURRENT = "65e026af82b2281370223745ad5c8f35f71344c0bc35d2d00b35809c81f45d8a"
HISTORICAL = "06e51fc3fa9b16fc1f27dc1dac2b917f4b915f2ed567b6c206b0932cbbfeaebc"
LENGTH = {CURRENT: 40513, HISTORICAL: 72}
COLD_ROOT = "/moved/session-preview"


def must(value, why):
    if not value:
        raise AssertionError(why)


def hash_file(p):
    must(p.is_file() and not p.is_symlink(), "expected regular file")
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def cmd(args):
    return subprocess.run(args, capture_output=True, text=True, timeout=25)


def success(args):
    p = cmd(args)
    must(p.returncode == 0, p.stderr[:3000])
    return json.loads(p.stdout)


def rejected(args, marker):
    p = cmd(args)
    must(p.returncode > 0 and not p.stdout.strip(), f"{marker}: unexpected exit/output: {p.returncode} {p.stdout[:300]}")
    must(bool(p.stderr.strip()), f"{marker}: missing diagnostic")
    return p.returncode


def mod(path):
    spec = importlib.util.spec_from_file_location("pinned_05e", path)
    v = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(v)
    return v


def tree(p):
    return {str(f.relative_to(p)): hash_file(f) for f in sorted(p.rglob("*")) if f.is_file()}


def descriptors(value):
    return {x["sha256"]: (x["bytes"], x["mime_type"]) for x in value}


def history_facts(rows):
    result = []
    for _, kind, value, row in rows:
        if kind == "history_mutated":
            fields = {k: row[k] for k in ("session_id","record_id","session_seq","timestamp_ms","execution_id","thread_id","turn_id")}
            fields.update({k: value[k] for k in ("previous_revision","new_revision","mutation","messages")})
            result.append(fields)
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for f in ("archive", "worker", "manifest", "verifier", "fixture", "run"):
        ap.add_argument("--"+f, type=Path, required=True)
    ap.add_argument("--control", type=Path, help="optional pinned PR10c previous binary for 2 differential source hashes")
    a = ap.parse_args()
    for p in (a.run,a.archive,a.verifier,a.worker,a.manifest,a.fixture):
        must(p.is_absolute() and p == p.resolve(), "use absolute canonical paths")
    must(not a.run.exists() and not a.run.is_relative_to(a.archive) and not a.archive.is_relative_to(a.run), "fresh target independent from donors required")
    for p, h in [(a.fixture,FIXTURE),(a.verifier,VERIFIER),(a.worker,WORKER)]:
        must(hash_file(p) == h, "pinned input mismatch: "+p.name)
    pinned_bin = hash_file(a.manifest)
    if a.control:
        must(hash_file(a.control) == "807de120574f245403b49ee9af20822c3b15b357bd34fd688a76bf65e082406a","wrong PR10c control")
    v = mod(a.verifier)
    a.run.mkdir(mode=0o700)
    tmp = a.run/"env"
    tmp.mkdir(mode=0o700)
    profiles={k:tmp/k for k in ("home","tmp","cache","data","state","config")}
    for p in profiles.values(): p.mkdir(mode=0o700)
    out = a.run/"output"
    out.mkdir(mode=0o700)
    env={"PATH":"/usr/bin","HOME":str(profiles["home"]),"TMPDIR":str(profiles["tmp"])}
    env.update({f"XDG_{k.upper()}_HOME":str(p) for k,p in profiles.items() if k not in ("home","tmp")})
    setup_prefix=["bwrap","--die-with-parent","--ro-bind","/","/","--bind",str(a.run),str(a.run),"--dev","/dev","--proc","/proc","--chdir",str(a.run),"--clearenv","--","/usr/bin/python3","-B"]
    setup=success(setup_prefix+[str(a.fixture),"--verifier",str(a.verifier),"--archive",str(a.archive),"--case",str(a.run/"inputs"),"--historical","intact"])
    must(setup["historical_sha256"]==HISTORICAL and setup["current_sha256"]==CURRENT,"wrong donors")
    rows=[]
    for b in ("jsonl","sqlite"):
        slot, _=v.shape(a.archive,b)[:2]
        donor=a.archive/f"http-{b}"/slot
        inp=a.run/"inputs"/f"http-{b}"/slot
        expected_paths = {"bundle.json", *LENGTH}
        expected_desc = {k:(length,"image/png") for k,length in LENGTH.items()}
        source_before={str(p):hash_file(p) for p in (*v.paths(inp,b),inp/"images"/HISTORICAL,*v.paths(donor,b))}
        def unchanged():
            must(all(hash_file(Path(p))==h for p,h in source_before.items()),"source input changed!")
        old_rows=v.journal(inp,b)
        old_facts=history_facts(old_rows)
        must(len(old_rows)==16 and len(old_facts)==4,"wrong journal")
        # Real old Open requires its canonical project dir to exist, but not the old
        # sessions directory. Nothing in the source tree is exposed as writable.
        old_sessions=a.archive/f"http-{b}"/"sessions"
        # Parent source tree is read-only; old workers may create private sidecar caches
        # when opening SQLite. Give only the *disposable* staging copy that latitude.
        protected=[]
        for f in (*v.paths(inp,b)[:3],inp/"images"):
            protected.extend(["--ro-bind",str(f),str(f)])
        stageprefix=["bwrap","--die-with-parent","--ro-bind","/","/","--dev","/dev","--proc","/proc","--bind",str(out),str(out),"--bind",str(tmp),str(tmp),"--bind",str(inp.parent),str(inp.parent),*protected,"--tmpfs",str(old_sessions),"--chdir",str(out),"--clearenv","--","/usr/bin/env",*[f"{k}={v}" for k,v in env.items()],"/bin/sh","-ec",
                     'test ! -e "$1"; test ! -e "$2"; shift 2; exec "$@"',"masked-original",str(donor/f"journal.{b}"),str(donor/"images"/CURRENT)]
        def producer(binary,*argv):
            return stageprefix + [str(binary),b,str(a.worker),str(inp),*map(str,argv)]
        d=out/(b+"-new")
        p=success(producer(a.manifest,"--stage-image-bundle",d))
        before=tree(d)
        must(set(before)==expected_paths and all(before[key]==key for key in LENGTH),"bundle set / digest mismatch")
        must(all((d/key).stat().st_nlink==1 and (d/key).stat().st_size==ln and (d/key).read_bytes()==(inp/"images"/key).read_bytes() for key,ln in LENGTH.items()),"bundle must own independent blob bytes")
        manifest=json.loads((d/"bundle.json").read_bytes())
        must(manifest["bundle_version"]==1 and len(manifest["images"])==2 and descriptors(manifest["images"])==expected_desc,"manifest descriptors")
        must(manifest["history"]["facts"]==old_facts,"old source fields / paths / provenance changed")
        old_hash=p["ordered_history_sha256"]
        if a.control:
            c=success(producer(a.control))
            must(c["ordered_history_sha256"]==old_hash and p["typed_records_sha256"]==c["typed_records_sha256"],"PR10c comparison")
        rejected(producer(a.manifest,"--stage-image-bundle",d),"overwrite")
        must(tree(d)==before,"existing bundle changed")
        # Change the physical location after the producer exits. Then present it at
        # yet another path in a minimal, read-only mount namespace.
        moved=out/(b+"-moved")
        d.rename(moved)
        def cold(bundle):
            return ["bwrap","--die-with-parent","--ro-bind","/usr","/usr","--symlink","usr/lib","/lib","--symlink","usr/lib64","/lib64","--symlink","usr/bin","/bin","--dev","/dev","--tmpfs","/tmp","--dir","/moved","--ro-bind",str(bundle),COLD_ROOT,
                    "--ro-bind",str(a.manifest),"/runner","--chdir","/","--clearenv","--","/bin/sh","-ec",
                    'test ! -e "$1"; test ! -e "$2"; test ! -e "$3"; test ! -e "$4"; shift 4; exec /runner read-image-bundle "$1"',
                    "cold",str(donor),str(inp),str(a.worker),str(a.archive/f"http-{b}"/"project"),COLD_ROOT]
        result=success(cold(moved))
        must(result["complete_session"] is False and result["history_messages"]==4 and result["history_revision"]==4 and result["fact_count"]==4,"wrong scope/fold")
        must(result["ordered_history_sha256"]==old_hash,"raw history must be source-equivalent")
        must(len(result["verified_images"])==2 and descriptors(result["verified_images"])==expected_desc,"cold reader didn't verify both blobs")
        resolved=result["resolved_images"]
        must(len(resolved)==1 and descriptors(resolved)=={CURRENT:expected_desc[CURRENT]} and resolved[0]["path"]==COLD_ROOT+"/"+CURRENT,"live history didn't resolve to destination path")
        # This pinned synthetic donor has an ordinary final checkpoint; preserve
        # its field order for serde's canonical compact JSON. Independent oracle
        # compares all four messages, changing only the one known image pathname.
        def history_hash(messages):
            return hashlib.sha256(b"".join(hashlib.sha256(json.dumps(m,ensure_ascii=False,separators=(",",":")).encode("utf-8")).digest() for m in messages)).hexdigest()
        visible=old_facts[-1]["messages"]
        must(old_facts[-1]["mutation"]=="checkpoint" and history_hash(visible)==old_hash,"unsupported oracle shape")
        images=[part["payload"]["Image"]["image"] for m in visible for part in m["parts"] if "Image" in part["payload"]]
        must(len(images)==1 and images[0]["id"]==CURRENT,"wrong oracle image")
        images[0]["path"]=COLD_ROOT+"/"+CURRENT
        must(history_hash(visible)==result["resolved_history_sha256"]!=old_hash,"unexpected bytes/identity change in resolved history")
        must(tree(moved)==before,"reader mutated bundle")
        checks={}
        for item, key, variant in (("current-missing",CURRENT,"missing"),("historical-missing",HISTORICAL,"missing"),("current-corrupt",CURRENT,"byte"),("historical-corrupt",HISTORICAL,"byte"),("current-size",CURRENT,"size"),("malformed-content-key",CURRENT,"key"),("current-link",CURRENT,"link")):
            bad=out/(b+"-"+item)
            shutil.copytree(moved,bad)
            blob=bad/key
            if variant=="missing":
                blob.unlink()
            elif variant=="byte":
                data=bytearray(blob.read_bytes()); data[-1]^=1; blob.write_bytes(data)
            elif variant=="link":
                # In-bundle, harmless, byte-identical target. No real/sensitive paths.
                # A plain read following the link would give the exact expected PNG.
                alias=bad/"same-png-copy"
                blob.rename(alias)
                blob.symlink_to(alias.name)
                must(blob.is_symlink() and blob.read_bytes()==(moved/key).read_bytes(),"invalid link control")
            else:
                obj=json.loads((bad/"bundle.json").read_bytes())
                row=next(x for x in obj["images"] if x["sha256"]==key)
                if variant=="size": row["bytes"]+=1
                else: row["sha256"]="not-a-content-key"
                (bad/"bundle.json").write_text(json.dumps(obj))
            checks[item]=rejected(cold(bad),item)
        unchanged()
        must(tree(moved)==before,"positive bundle changed")
        rows.append(dict(backend=b,source_and_input_unchanged=True,source_facts_identical=4,
                         current_png_bytes=LENGTH[CURRENT],old_request_only_png_bytes=LENGTH[HISTORICAL],
                         independent_owned_blobs=2,relocated_without_donor_worker=True,live_attachments_rebound=1,
                         matches_previous_reader=bool(a.control),overwrite_refused=True,negative_cold_reads=checks,
                         staged_manifest_sha256=before["bundle.json"],native_sha256=pinned_bin,complete_session=False))
        print(json.dumps(rows[-1]),flush=True)
    (a.run/"results.json").write_text(json.dumps(rows,indent=2)+"\n")

if __name__=="__main__":
    sys.dont_write_bytecode=True
    main()
