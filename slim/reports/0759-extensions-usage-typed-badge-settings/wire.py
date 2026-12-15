#!/usr/bin/env python3
"""Byte comparison oracle for the real Usage worker; no model, network or real profile."""
import hashlib, itertools, json, os, queue, subprocess, sys, tempfile, threading
from pathlib import Path

BINARY, MANIFEST = map(lambda p: Path(p).resolve(), sys.argv[1:3])
KEYS = ("badge_display", "badge_length", "badge_labels")
OPTIONS = (("title","icon","cache","input","output","all"),
           ("compact","exact"), ("named","bare"))
EXTRA = ("", "unknown", "TITLE", None, False, 1)
digest = hashlib.sha256()
frames = writes = inputs = raw_bytes = 0
with tempfile.TemporaryDirectory(prefix="usage-picker-") as tmp:
    p = subprocess.Popen([BINARY], cwd=tmp,
        env=dict(os.environ, XDG_CONFIG_HOME=tmp, TZ="UTC"), stdin=subprocess.PIPE,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    inbox = queue.Queue()
    def reader():
        for raw in p.stdout:
            inbox.put(raw)
        inbox.put(None)
    output = threading.Thread(target=reader, daemon=True)
    output.start()
    def send(typ, **args):
        global inputs
        inputs += 1
        p.stdin.write(json.dumps(dict(type=typ, context="local-picker", **args)).encode()+b"\n")
        p.stdin.flush()
    def wait(check, *, allow_write=False):
        global frames,writes,raw_bytes
        while True:
            raw = inbox.get(timeout=5)
            assert raw is not None, p.stderr.read()
            m = json.loads(raw)
            frames+=1; raw_bytes+=len(raw); digest.update(raw)
            if m["type"]=="set_visual_preferences":
                assert allow_write, m
                writes+=1
            assert m["type"] not in {"error","content_error"}, m
            if check(m):
                return m
    def page(view, expected, *, surface="page"):
        send("render",view=view,surface=surface,session_dir=None)
        m = wait(lambda m:m.get("view")==view and m["type"]=="view")
        if surface=="page":
            assert tuple(r["id"] for r in m["root"]["children"]) == (
                "badge-display","badge_length","badge_labels"),m
            for row,k,opts in zip(m["root"]["children"],KEYS,OPTIONS,strict=True):
                c = row["control"]
                assert c["id"]==c["action"]==k and tuple(o["value"] for o in c["options"])==opts,m
                picked = [o["value"] for o in c["options"] if o["selected"]]
                assert picked == [expected[k] if expected.get(k) in opts else opts[0]],m
        return m
    rev=0
    def context(prefs):
        global rev
        rev+=1
        send("context",session_dir=None,workspace="",
             window_visual=dict(revision=rev,preferences=prefs))
    def close(view):
        send("close",view=view)
    try:
        manifest = json.loads(MANIFEST.read_bytes())
        send("hello",protocol=1,workspace="",features=manifest["required_features"])
        n=0
        for combo in itertools.product(*(chain+EXTRA for chain in OPTIONS)):
            vals=dict(zip(KEYS,combo))
            context(vals)
            name=f"page-{n}"; page(name,vals); close(name)
            badge=f"badge-{n}"
            send("render",view=badge,surface="badge",session_dir=None)
            m=wait(lambda m:m["type"]=="badge" and m.get("view")==badge)
            assert m["face"]["type"] == ("icon" if combo[0]=="icon" else "text"),m
            if combo[0]!="icon":
                assert m["face"]["text"]=="Объём",m
            close(badge); n+=1
        vals={"unrelated":"preserve"}
        context(vals); page("configured",vals)
        bad=0
        for k in (*KEYS,"unknown","badge-display",""):
            allowed=OPTIONS[KEYS.index(k)] if k in KEYS else ()
            for value in (*EXTRA,*itertools.chain.from_iterable(OPTIONS)):
                if value in allowed: continue
                send("action",view="configured",action=k,value=value,sequence=n+1)
                v=f"fence-{n}"
                page(v,vals,surface="preview"); close(v)
                bad+=1;n+=1
        for k,opts in zip(KEYS,OPTIONS,strict=True):
            for value in opts[1:]+opts[:1]:
                send("action",view="configured",action=k,value=value,sequence=n+1); n+=1
                m=wait(lambda m:m["type"]=="set_visual_preferences",allow_write=True)
                if value==opts[0]: vals.pop(k)
                else: vals[k]=value
                assert m["expected_revision"]==rev and m["values"]==vals,m
                rev+=1
                send("visual_preferences_result",id=m["id"],revision=rev,values=vals,error=None)
                v=f"fence-{n}";page(v,vals);close(v)
        close("configured")
        for surface in ("preview","badge"):
            v=f"ignored-{surface}"
            send("render",view=v,surface=surface,session_dir=None)
            wait(lambda m:m.get("view")==v)
            send("action",view=v,action="badge_display",value="icon",sequence=n+1); n+=1
            page("no-write",vals);close("no-write");close(v)
        p.stdin.close()
        assert p.wait(timeout=5)==0, p.stderr.read()
        output.join(5)
        while not inbox.empty():
            raw=inbox.get()
            if raw is not None:
                m=json.loads(raw); assert m["type"]!="set_visual_preferences",m
                frames+=1;raw_bytes+=len(raw);digest.update(raw)
        assert not p.stderr.read()
    finally:
        if p.poll() is None: p.kill(); p.wait()
print(f"combos=768 refusals={bad} writes={writes} inputs={inputs} frames={frames} raw_bytes={raw_bytes} sha256={digest.hexdigest()}")
