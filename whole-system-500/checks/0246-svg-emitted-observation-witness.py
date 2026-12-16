# Isolated deterministic string functions only. No imports from project files or actual endpoint/GUI.
import json,sys
"""Small deterministic sources; raster size, not source length, drives SVG churn."""
import hashlib

LANGUAGE = "memory-svg"
WIDTH, HEIGHT = 1280, 280
STAGES = 16


def source(stage):
    if type(stage) is not int or not 0 <= stage < STAGES:
        raise ValueError("stage must be an integer in 0..15")
    return f"stage={stage:02d}"


def stage_from_source(value):
    for stage in range(STAGES):
        if value == source(stage):
            return stage
    raise ValueError("source is not an exact corpus stage")


def markdown(stage):
    return f"```{LANGUAGE}\n{source(stage)}\n```"


def svgs(stage):
    source(stage)
    results = []
    for index in range(2):
        color = f"#{(stage * 63 + index * 97 + 40) % 256:02x}{(stage * 31 + index * 71 + 70) % 256:02x}{(stage * 17 + index * 43 + 100) % 256:02x}"
        results.append(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}">'
                       f'<rect width="{WIDTH}" height="{HEIGHT}" fill="{color}"/>'
                       '<path d="M 0 0 L 1280 280 M 0 280 L 1280 0" stroke="#ffffff" stroke-width="8"/>'
                       f'<text x="48" y="155" fill="#ffffff" font-size="56">SVG STAGE {stage:02d} / {index + 1}</text>'
                       '</svg>')
    return results


def hashes(stage):
    return [hashlib.sha256(svg.encode()).hexdigest() for svg in svgs(stage)]


def manifest():
    return {"language": LANGUAGE, "width": WIDTH, "height": HEIGHT,
            "stages": [{"stage": stage, "source": source(stage), "markdown": markdown(stage), "svg_sha256": hashes(stage)}
                       for stage in range(STAGES)]}

def before(svgs):
    def response(message):
        content = message["content"]
        if message.get("surface") != "content":
            raise ValueError("Unexpected synthetic renderer surface")
        language = content.get("language")
        if language == LANGUAGE:
            stage = stage_from_source(content["source"])
        elif language == "text/markdown":
            matches = [stage for stage in range(STAGES) if content["source"] == markdown(stage)]
            if not matches:
                raise ValueError("Markdown source is not an exact synthetic fence")
            stage = matches[0]
        else:
            raise ValueError("Unexpected synthetic renderer language")
        root = {"type": "stack", "direction": "column", "children": [
            {"type": "svg", "source": svg, "width": WIDTH, "height": HEIGHT} for svg in svgs(stage)]}
        return ({"type": "view", "view": message["view"], "session_dir": message.get("session_dir"),
                 "sequence": 0, "source_revision": content.get("source_revision"), "root": root},
                {"stage": stage, "language": language, "view": message["view"], "source_revision": content.get("source_revision"),
                 "svg_sha256": hashes(stage)})
    return response

def after(svgs):
    def response(message):
        content = message["content"]
        if message.get("surface") != "content":
            raise ValueError("Unexpected synthetic renderer surface")
        language = content.get("language")
        if language == LANGUAGE:
            stage = stage_from_source(content["source"])
        elif language == "text/markdown":
            matches = [stage for stage in range(STAGES) if content["source"] == markdown(stage)]
            if not matches:
                raise ValueError("Markdown source is not an exact synthetic fence")
            stage = matches[0]
        else:
            raise ValueError("Unexpected synthetic renderer language")
        root = {"type": "stack", "direction": "column", "children": [
            {"type": "svg", "source": svg, "width": WIDTH, "height": HEIGHT} for svg in svgs(stage)]}
        return ({"type": "view", "view": message["view"], "session_dir": message.get("session_dir"),
                 "sequence": 0, "source_revision": content.get("source_revision"), "root": root},
                {"stage": stage, "language": language, "view": message["view"], "source_revision": content.get("source_revision"),
                 "svg_sha256": [hashlib.sha256(node["source"].encode()).hexdigest()
                                for node in root["children"]]})
    return response

def validate(rows,expected_stages):
    for row in rows:
        stage = row["stage"]
        if (type(stage) is not int or not 0 <= stage < STAGES
                or row["svg_sha256"] != expected_stages[stage]["svg_sha256"]):
            raise RuntimeError("Renderer receipt differs from deterministic corpus")
    return rows

def digest(body):
    return hashlib.sha256(body.encode('utf-8')).hexdigest()

canon=manifest()["stages"]
events=[]
original=svgs
def counted(stage):
    events.append(stage)
    return original(stage)
svgs=counted
stats=dict(stable=0,calls_before=0,calls_after=0,wrong_request=0,unobserved_before=0,unobserved_after=0,perturbed=0)
for stage in range(STAGES):
    row=canon[stage]
    expected=row["svg_sha256"]
    assert expected==[digest(s) for s in original(stage)] and len(set(expected))==2
    for lang,body in [(LANGUAGE,source(stage)),("text/markdown",markdown(stage))]:
        for with_dir in (True,False):
            for with_rev in (True,False):
                msg={"surface":"content","view":f"example-{stage}","content":{"language":lang,"source":body}}
                if with_dir: msg["session_dir"]="fixture"
                if with_rev: msg["content"]["source_revision"]=stage
                events.clear()
                old=before(counted)(msg)
                assert events==[stage,stage]
                stats["calls_before"]+=len(events)
                events.clear()
                new=after(counted)(msg)
                assert events==[stage]
                stats["calls_after"]+=len(events)
                assert old==new and json.dumps(old,separators=(",",":"))==json.dumps(new,separators=(",",":"))
                reply,receipt=new
                assert receipt["svg_sha256"]==expected==[digest(child["source"]) for child in reply["root"]["children"]]
                assert validate([receipt],canon)==[receipt]
                stats["stable"]+=1
        # Independent expected manifest above, perturb only the renderer's imported alias.
        payload=original(stage)
        for changed in [payload[::-1],payload[:1],[payload[0]]*2,[payload[0],payload[1].replace("SVG STAGE","Ступень")]]:
            assert changed!=payload
            give=lambda _:changed
            reply_a,r_a=before(give)(msg)
            reply_b,r_b=after(give)(msg)
            assert reply_a==reply_b
            actual=[child["source"] for child in reply_b["root"]["children"]]
            assert actual==changed and r_a["svg_sha256"]==expected and r_b["svg_sha256"]==[digest(s) for s in actual]!=expected
            assert validate([r_a],canon)==[r_a]
            stats["unobserved_before"]+=1
            try:validate([r_b],canon)
            except RuntimeError as err:
                assert str(err)=="Renderer receipt differs from deterministic corpus"
            else:stats["unobserved_after"]+=1
            stats["perturbed"]+=1
            if stage==0 and lang==LANGUAGE and changed==payload[::-1]:
                swapped={"canonical":expected,"old":r_a["svg_sha256"],"new":r_b["svg_sha256"],"emitted":[digest(s) for s in actual]}
def failure(f,msg):
    try:f(msg)
    except (ValueError,KeyError,AttributeError) as err:return (type(err).__name__,str(err))
    raise AssertionError("expected failure")
for bad in [{},{"content":{}},{"surface":"bad","content":{}},{"surface":"content","content":None},
            {"surface":"content","content":{"language":"memory-svg"}},
            {"surface":"content","view":"v","content":{"language":"x","source":""}},
            {"surface":"content","view":"v","content":{"language":LANGUAGE,"source":"stage=16"}},
            {"surface":"content","view":"v","content":{"language":LANGUAGE,"source":"stage=0"}},
            {"surface":"content","view":"v","content":{"language":"text/markdown","source":markdown(0)+"\n"}},
            {"surface":"content","content":{"language":LANGUAGE,"source":source(0)}}]:
    assert failure(before(counted),bad)==failure(after(counted),bad)
    stats["wrong_request"]+=1
assert stats["unobserved_after"]==0
print(json.dumps(dict(python=sys.version.split()[0],counts=stats,swapped=swapped),sort_keys=True))
