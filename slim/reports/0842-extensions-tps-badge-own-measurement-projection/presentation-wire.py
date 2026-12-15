"""TPS badge/popup projections through a real worker and local telemetry; no writes."""
import hashlib
import importlib.util
import sys
from pathlib import Path

binary = Path(sys.argv[1]).resolve()
spec = importlib.util.spec_from_file_location("tps_scope_probe", sys.argv[2])
harness = importlib.util.module_from_spec(spec)
spec.loader.exec_module(harness)

LOADING = "Загрузка TPS…"
EMPTY = "Нет данных TPS"
LIVE = "Текущая скорость, оценка"
RECENT = "TPS последнего запроса"
FAILED = "Не удалось получить TPS"
UNMEASURED = "Провайдер не сообщил число выходных токенов."

def check_badge(worker, view, scope, title, face, hidden):
    frame = worker.keep(view, view, lambda f: f["type"] == "badge")
    assert frame == {
        "type":"badge", "view":view, "session_dir":scope[1],
        "hidden":hidden, "title":title, "lines":[],
        "face":{"type":"text","text":face,"tone":"muted"},
    }, (view,title,face,hidden,frame)

def case(worker, listener, index, measurement, hide, live, decimal, selected=True):
    scope = ("case", f"/fixture/tps-presentation/{index}")
    view = f"badge-{index}"
    worker.send("context", scope, workspace="/fixture",
                window_visual={"revision":index+1,"preferences":{
                    "hide_when_empty":hide, "precision":"decimal" if decimal else "whole"}})
    model = harness.MODELS[0]
    values = {"config":{"model":{"provider":harness.PROVIDER,"name":model}} if selected else {}}
    if live:
        active = False if live in ("matched","other") else None
        metric_model = "other" if live == "other" else model
        values.update(execution={"active":active}, generation_metrics={
            "model":{"provider":harness.PROVIDER,"model":metric_model},
            "live_tps":0.25, "ttft_ms_sum":620, "ttft_samples":2})
    worker.send("session_snapshot", scope, state=values, entries=[])
    worker.render(scope, view, "badge")
    gate = (listener.expect("/usage/latest", scope, model) if selected
            else listener.expect("/usage/latest", scope))
    if measurement == "loading":
        gate.reply(None)
        title, face, hidden = LOADING,"— TPS",hide
        reason = "Загрузка…"
    elif measurement == "empty":
        gate.reply({"requests":[]})
        title, face, hidden = EMPTY,"— TPS",hide
        reason = ("Появится после завершённого запроса выбранной модели." if selected
                  else "Появится после завершённого запроса.")
    elif measurement == "failed":
        gate.reply({"error":"fixture unavailable"}, status=503)
        title, face, hidden = FAILED,"— TPS",False
        reason = None
    else:
        output = dict(recent=37, zero=0, unmeasured=None)[measurement]
        gate.reply(harness.request_data(model, output))
        if output is None:
            title, face, hidden = EMPTY,"— TPS",hide
            reason = UNMEASURED
        else:
            rate = {True:{37:"37,0",0:"0,0"},False:{37:"37",0:"0"}}[decimal][output]
            title, face, hidden = RECENT, f"{rate} TPS", False
            reason = None
    if live == "matched":
        title, face, hidden = LIVE, "≈0,2 TPS" if decimal else "≈<1 TPS", False
    check_badge(worker, view, scope, title, face, hidden)
    worker.send("close", scope, view=view)

    # These states have no completed measurement, so the popup can retain
    # its detailed diagnostics without triggering an unrelated mean request.
    if measurement in ("unmeasured","loading","failed") or measurement=="empty":
        popup = f"popup-{index}"
        worker.render(scope, popup, "popup")
        if measurement == "empty":
            listener.expect("/usage", scope).reply({"requests":[]})
        frame = worker.keep(popup, popup, lambda f:f["type"]=="view")
        rows = [node.get("text") for node in frame["root"]["children"]]
        assert rows[0] == (f"Сейчас {face}" if live=="matched" else "Последний · — TPS"), (scope,rows)
        if live == "matched":
            assert len(rows) == 2 and rows[1]=="До первого токена · 310\u00a0мс", (scope, rows)
        else:
            if measurement=="failed":
                assert rows[1].startswith("Не удалось получить скорость: "), (scope, rows)
            else:
                assert rows[1]==reason, (scope, rows, reason)
        worker.send("close", scope, view=popup)

with harness.listener() as listener:
    worker=harness.Worker(binary,listener)
    try:
        index=0
        for hide in (False,True):
            for measurement in ("loading","empty","unmeasured","failed","recent","zero"):
                for live in (None,"matched","other","inactive"):
                    case(worker,listener,index,measurement,hide,live,decimal=hide)
                    index+=1
        case(worker,listener,index,"empty",True,None,decimal=False,selected=False)
        # Absence of an address is distinct from no model and no server.
        for hide in (False,True):
            scope=(f"unaddressed-{hide}",None)
            worker.send("context",scope,workspace="/fixture",window_visual={
                "revision":1,"preferences":{"hide_when_empty":hide}})
            worker.snapshot(scope,harness.MODELS[0],active=False,live=17.5)
            worker.render(scope,scope[0],"badge")
            check_badge(worker,scope[0],scope,EMPTY,"— TPS",hide)
            worker.send("close",scope,view=scope[0])
            worker.render(scope,scope[0],"popup")
            worker.keep(f"unaddressed-popup-{hide}",scope[0],
                        harness.popup("Последний · — TPS","Нет активной сессии."))
            worker.send("close",scope,view=scope[0])
        listener.quiet(.05)
        worker.send("hello",protocol=1,features=harness.FEATURES,workspace="/fixture")
        scope=("offline","/fixture/tps-presentation/offline")
        worker.snapshot(scope,harness.MODELS[0])
        worker.render(scope,"offline","badge")
        check_badge(worker,"offline",scope,LOADING,"— TPS",True)
        listener.quiet(.05)
    finally:
        for gate in listener.gates:
            gate.ready.set()
        worker.finish()
    data=bytes(worker.selected) + harness.encode({"http":listener.requests})
    assert (worker.count,len(listener.requests))==(87,58), (worker.count,len(listener.requests))
    print(worker.count,len(listener.requests),len(data),hashlib.sha256(data).hexdigest())
