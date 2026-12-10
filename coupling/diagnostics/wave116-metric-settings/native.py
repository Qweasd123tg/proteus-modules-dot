from pathlib import Path
import itertools
import json
import subprocess
import sys

VIEW_FEATURE="preferences.visual.v1"
BADGE_FEATURE="surfaces.badge.ring_display.v1"
FORMATS=["ring_number","ring","number"]
UNSET=object()
cases_a=list(itertools.product([UNSET,False,True,"true",None],[UNSET,*FORMATS,"unknown",23,None]))
def config(hide,display):
    prefs={}
    for key,value in [("hide_when_empty",hide),("ring_display",display)]:
        if value is not UNSET:
            prefs[key]=value
    return prefs
def scope(id,rev,prefs):
    return {"type":"context","context":id,"workspace":"/synthetic","session_dir":"/synthetic/shared",
            "window_visual":{"revision":rev,"preferences":prefs}}
def render(id,view):
    return {"type":"render","context":id,"view":view,"surface":"page","session_dir":"/synthetic/shared"}
def args(preference_flag, ring_feature):
    features=([VIEW_FEATURE] if preference_flag else [])+([BADGE_FEATURE] if ring_feature else [])
    messages=[{"type":"hello","protocol":4,"features":features}]
    expected=[]
    for i,(hide,display) in enumerate(cases_a):
        name=f"ctx-{i}"
        view=f"page-{i}"
        messages.append(scope(name,1,config(hide,display)))
        messages.append(render(name,view))
        expected.append((view,hide,display))
        messages.append({"type":"close","context":name,"view":view})
        messages.append({"type":"close_context","context":name})
    if preference_flag:
        # A and B are independent windows displaying the same session.
        messages += [scope("A",1,config(False,"ring")),scope("B",1,config(True,"number")),
                     render("A","pa"),render("B","pb"),scope("A",2,config(True,"ring_number")),
                     render("B","pb2")]
        expected += [("pa",False,"ring"),("pb",True,"number"),
                     ("pa",True,"ring_number"),("pb2",True,"number")]
    return messages,expected
def check_output(raw, ext, has_visual, expected):
    if ext=="context":
        default_hide=False
        with_ring=True
    else:
        default_hide=True
        with_ring=False
    frames=[json.loads(row) for row in raw.splitlines()]
    assert len(frames)==len(expected),(ext,has_visual,len(frames),len(expected))
    for doc,(view,hide,display) in zip(frames,expected):
        assert doc["type"]=="view" and doc["view"]==view,(ext,doc)
        children=doc["root"]["children"]
        assert len(children)==(2 if with_ring else 1),(ext,children)
        resolved_hide=hide if has_visual and type(hide) is bool else default_hide
        vis=children[0]
        options=vis["control"]["options"]
        assert [d for d in options if d["selected"]][0]["value"] is resolved_hide
        assert len(options)==2 and vis["control"]["action"]=="hide_when_empty"
        assert ("reset" in vis)==(resolved_hide!=default_hide)
        if with_ring:
            resolved_display=display if has_visual and display in FORMATS else FORMATS[0]
            mode=children[1]
            assert [o["value"] for o in mode["control"]["options"]]==FORMATS
            assert [o["value"] for o in mode["control"]["options"] if o["selected"]]==[resolved_display]
            assert mode["control"]["action"]=="ring_display"
            assert ("reset" in mode)==(resolved_display!=FORMATS[0])
    return len(frames)
def exercise(ext,variant):
    all_frames=[]
    count=0
    for visual,ring_feature in itertools.product([False,True],repeat=2):
        messages,expected=args(visual,ring_feature)
        data=("\n".join(json.dumps(m,ensure_ascii=False) for m in messages)+"\n").encode()
        ps=subprocess.run(["bin/"+variant+"-"+ext],input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=8,check=True)
        assert not ps.stderr,(ext,variant,ps.stderr.decode())
        count+=check_output(ps.stdout,ext,visual,expected)
        all_frames.append(ps.stdout)
    wire=b"".join(all_frames)
    Path(variant,f"{ext}-native-wire.ndjson").write_bytes(wire)
    print(variant,ext,count)
    return wire
variants=sys.argv[1:] or ["before","after","stack-before","stack-after"]
for ext in ["context","tps"]:
    by_variant={v:exercise(ext,v) for v in variants}
    for l,r in zip(variants[::2],variants[1::2]):
        assert by_variant[l]==by_variant[r],(ext,l,r)
