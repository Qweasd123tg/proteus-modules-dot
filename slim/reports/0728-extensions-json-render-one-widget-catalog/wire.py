"""Actual JSON Render worker, closed display-only fixtures; no external assets."""
import collections
from dataclasses import dataclass
import hashlib
import itertools
import json
from pathlib import Path
import subprocess
import sys


def to_json(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


@dataclass
class Case:
    source: str
    error: str | None = None
    language: str = "json-render"
    good: bool | None = None
    output_key: str | None = None


def packet(value, error=None, good=None, key=None):
    return Case(to_json(value), error, "json-render", good, key)


KINDS = {
    "stack":["Stack"],
    "card":["Card"],
    "text":["Text"],
    "metric":["Metric"],
    "table":["Table"],
    "bar_chart":["BarChart"],
    "tabs":["Tabs"],
    "svg":["Svg","SVG"],
}
PROPS = {
    "stack":{"direction":"column","gap":"medium"},
    "card":{"title":"Отчёт 🦀"},
    "text":{"text":"Содержимое\n😀", "mono": True},
    "metric":{"label":"Счётчик","value":"4","tone":"success"},
    "table":{"columns":["x","y"],"rows":[["α","3.14"]],"filterable":True},
    "bar_chart":{"unit":"шт.","bars":[{"label":"λ","value":4.2,"tone":"#bb2233"}]},
    "svg":{"source":"<svg width=\"30\" height=\"15\"/>","width":30,"height":15},
}


def wrap(spelling, canonical, named, extra=None):
    props=dict(PROPS.get(canonical,{}))
    if canonical=="tabs":
        props.update({"labels":["demo"]} if named else {"tabs":[{"label":"demo","children":[]}]})
    if extra:
        props.update(extra)
    if named:
        return {"root":"r","elements":{"r":{"type":spelling,"props":props,
                   **({"children":["leaf"]} if canonical=="tabs" else {})},
                **({"leaf":{"type":"Text","props":{"text":"Demo"}}} if canonical=="tabs" else {})}}
    return {"type":spelling, **props}


def fixtures():
    # Independently authored table: each admitted spelling and both dialects.
    for canonical,aliases in KINDS.items():
        spellings=[canonical,*aliases,canonical.upper(),canonical+" ",canonical+"σ"]
        for spelling,named in itertools.product(dict.fromkeys(spellings),[False,True]):
            ok=spelling==canonical or named and spelling in aliases
            error=None if ok else "unsupported display widget "+json.dumps(spelling,ensure_ascii=False)
            yield packet(wrap(spelling,canonical,named),error=error,good=ok,key=canonical if ok else None)

    # Each supported kind exercises malformed properties and stored JSON shapes.
    issues=[{"stray":None}, {"children":"missing"}, {"tone":"semantic?"},
            {"filterable":"no"}, {"single_line":0}, {"title":12}, {"size":"huge"},
            {"label":False}, {"value":7.2}, {"rows":[[False,1]]}, {"rows":[1]},
            {"columns":[0]}, {"count":32}, {"width":0}, {"width":4097},
            {"height":None}, {"source":"  "},{"bars":[{"label":"x","value":-0.5}]},
            {"direction":"diagonal"}, {"gap":4}, {"unit":None}]
    for kind,alias in KINDS.items():
        for spelling,named,issue in itertools.product([kind,*alias],[False,True],issues):
            yield packet(wrap(spelling,kind,named,issue))
    for sample in (None,True,False,0,1.25,[],["stack"],"stack",{},{"type":None},{"type":[]},
                   {"elements":None,"root":"a"},{"elements":[],"root":"a"},
                   {"elements":{},"root":True},{"elements":{},"root":"a","bad":"outer"},
                   {"root": "a","elements":{}}):
        yield packet(sample,good=False)

    # The resolve pass finishes structural checks before property validation.
    for order in itertools.permutations(("bad-props","bad-link","repeated")):
        poisons={
            "bad-props":{"type":"Metric","props":{"label":False,"value":"value"}},
            "bad-link":{"type":"Stack","children":["missing"]},
            "repeated":{"type":"Card","children":["repeated"]},
        }
        first_break=[x for x in order if x!="bad-props"][0]
        bad="missing" if first_break=="bad-link" else "repeated"
        source={"root":"r","elements":{
            "r":{"type":"Stack","children":list(order)},
            **poisons}}
        yield packet(source,error=f'unknown or repeated element "{bad}"',good=False)
    for order in itertools.permutations(("good","loose","dead")):
        elements={name:{"type":"Stack","children":[]} for name in order}
        elements["loose"]={"type":"Text","props":{"text":"unreachable"}}
        yield packet({"root":"good","elements":elements},error="some elements are unreachable from the root",good=False)
    for source in [
        {"root":"r","elements":{"r":{"type":"Text","props":{"text":"x"},"children":["nonempty"]}}},
        {"root":"r","elements":{"r":{"type":"Tabs","props":{"labels":[None]},"children":["missing"]}}},
        {"root":"r","elements":{"r":{"type":"Tabs","props":{"labels":[],"unknown":True},"children":["missing"]}}},
        {"root":"r","elements":{"r":{"type":"Card","props":[],"children":["missing"]}}},
        {"root":"r","elements":{"r":{"type":"Card","props":{"type":1},"children":["missing"]}}},
        {"root":"r","elements":{"r":{"type":"Card","props":{"children":["a"]},"children":0}}},
        {"root":"r","elements":{"r":{"type":"Card","children":[1]}}},
        {"root":"r","elements":{"r":{"type":"Card","children":"x"}}},
        {"root":"r","elements":{"r":{"type":"Card","children":["same","same"]},"same":{"type":"Text","props":{"text":"x"}}}},
    ]:
        yield packet(source,good=False)

    # Allow prior alias and standard-name combinations inside the same tree.
    leaves = ["text","metric","table","bar_chart","svg"]
    for named in (False,True):
        for n in [0,1,23,24,25,26,350,1998,1999,2000]:
            if named:
                if n<27:
                    parts={str(i):{"type":"Stack" if i%2 else "stack","children":[str(i+1)]}
                           for i in range(n)}
                    parts[str(n)]={"type":"Text","props":{"text":f"child-{n}"}}
                    doc={"root":"0","elements":parts}
                    valid=n<=24
                else:
                    parts={str(i):{"type":KINDS[k][i%len(KINDS[k])],"props":PROPS[k]}
                           for i,k in ((i,leaves[i%len(leaves)]) for i in range(n))}
                    parts["root"]={"type":"Card","children":[str(i) for i in range(n)]}
                    doc={"root":"root","elements":parts}
                    valid=n<2000
            elif n<27:
                doc={"type":"text","text":f"child-{n}"}
                for _ in range(n):
                    doc={"type":"stack","children":[doc]}
                valid=n<=24
            else:
                doc={"type":"card","children":[{"type":leaves[i%len(leaves)],**PROPS[leaves[i%len(leaves)]]}
                     for i in range(n)]}
                valid=n<2000
            yield packet(doc,good=valid)
        for n in [26,27,28,29]:
            text="x"*(256*1024-n)
            yield packet({"type":"text","text":text},good=len(to_json({"type":"text","text":text}).encode())<=262144) if not named else packet(
                {"root":"r","elements":{"r":{"type":"Text","props":{"text":text}}}},good=False)
    for raw in ['{"type":"Unknown","type":"text","text":"last wins"}',
                '{"type":"text","type":"Unknown","text":"last wins"}',
                '{"root":"r","elements":{"r":{"type":"Card"}},"elements":null}',
                '{"type":"text","text":"x"}[]','{"type":"text"', '', ' ', 'null']:
        yield Case(raw)
    for raw in ("<svg width=\"38\" height=\"49\"/>", "  ", "<svg viewBox=\"0 0 25 15\"/>",
                "<svg width=\"38\" height=\"49\"/>"):
        yield Case(raw,None,"svg",bool(raw.strip()))
    yield Case("{}", "unsupported visualization language \"fixture-unknown\"", "fixture-unknown", False)


def test(exe, cases, filter_enabled):
    features=["surfaces.content.v1","widgets.svg.v1","surfaces.preview.v1"]
    if filter_enabled:
        features.append("widgets.table.filterable.v1")
    def batch(rows):
        raw=(to_json({"type":"hello","protocol":1,"features":features})+"\n").encode()
        raw+=("".join(to_json({"type":"render","context":"probe","view":"sample",
            "session_dir":"/fixture","surface":"content", "content":{
                "language":row.language,"source":row.source,"source_revision":i,"context":{}}})+"\n"
            for i,row in rows)).encode()
        return subprocess.run([exe],input=raw,capture_output=True,check=True,timeout=30)

    whole=hashlib.sha256()
    counters=collections.Counter()
    num_bytes=0
    for start in range(0,len(cases),64):
        group=list(enumerate(cases[start:start+64], start+1))
        done=batch(group)
        assert not done.stderr,done.stderr
        parsed=[json.loads(line) for line in done.stdout.splitlines()]
        assert len(parsed)==len(group),len(parsed)
        whole.update(done.stdout)
        num_bytes+=len(done.stdout)
        for (i,row),result in zip(group,parsed):
            assert result["source_revision"]==i,(i,result)
            status=result["type"]=="view"
            if row.good is not None:
                assert status==row.good,(i,row.source[:180],result.get("error"))
            if row.error is not None:
                assert not status and result["error"]==row.error,(i,row.source[:180],result.get("error"),row.error)
            if row.output_key:
                assert result["root"]["type"]==row.output_key
            if status and result["root"].get("type")=="table":
                assert ("filterable" in result["root"])==filter_enabled
            counters[result["type"]]+=1
    return len(cases),num_bytes,sorted(counters.items()),whole.hexdigest()


if __name__=="__main__":
    cases=list(fixtures())
    results=[]
    for exe in sys.argv[1:]:
        outcome=tuple(test(str(Path(exe).resolve()),cases,b) for b in [False,True])
        results.append(outcome)
        print(*outcome,flush=True)
    assert all(outcome==results[0] for outcome in results),results
