"""Compare actual offline readers. All rows are invented; no I/O/network."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]) / "examples/performance/history-scale"))
from clone_read import snapshot_summary
from fixtures import check_snapshot
from ui_probe import check_display_rows

def run(fn):
    try:
        return {"value":fn()}
    except (ValueError, TypeError, AttributeError, KeyError) as exc:
        return {"exception":[type(exc).__name__,str(exc)]}

def shape(rows, before, *, history_mode):
    value = dict(session_id="fiction",transcript=rows)
    if history_mode in ("object","metadata"):
        value["history"] = dict(before=before)
        if history_mode=="metadata":
            value["history"].update(revision="opaque-fixture",base=None)
    elif history_mode=="empty":
        value["history"]={}
    elif history_mode=="null":
        value["history"]=None
    return value

summary=[]
for n in (0,1,49,50,51,100,257):
    rows = [dict(message_id=str(i),text=f"Синтетика {i} 🌧\u2028\u2029\n",role="user") for i in range(n)]
    for shown in sorted({0, min(20,n),min(49,n),min(50,n),n}):
        for compacted in (False,True):
            notice = [{"role":"system","text":"Контекст автоматически сжат","message_id":None}] if compacted else []
            tail = rows[n-shown:] + notice
            omitted = n - shown
            modes = ["object","metadata"] + (["missing","null","empty"] if not omitted else [])
            for mode in modes:
                want = dict(session_id="fiction",rows=n,tail=rows[-50:],seed_compacted=compacted)
                seed = dict(session_id="fiction", rows=n, tail=rows[-50:])
                if compacted:
                    seed["seed_compaction"]={"changed":True}
                snapshot = shape(tail, omitted, history_mode=mode)
                for form in ("unchanged","wrong-id","active","bad-last"):
                    selected = dict(snapshot)
                    if form=="wrong-id":
                        selected["session_id"]="foreign-fixture"
                    elif form=="active":
                        selected["execution"]={"active":{"id":"fixture-active"}}
                    elif form=="bad-last" and tail:
                        selected["transcript"]=[*tail[:-1],dict(tail[-1],text="altered text")]
                    summary.append([n,shown,compacted,mode,form,
                                    run(lambda: check_snapshot(selected,want)),
                                    run(lambda: check_display_rows(selected,seed,exact=True)),
                                    run(lambda: check_display_rows(selected,seed,exact=False)),
                                    run(lambda: snapshot_summary(selected,"fiction"))])
print(json.dumps(summary,ensure_ascii=False,separators=(",",":"),sort_keys=True))
print(f"cases={len(summary)} outcomes={4*len(summary)}",file=sys.stderr)
