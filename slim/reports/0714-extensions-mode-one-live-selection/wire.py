"""Compare the complete raw stdio transcript; no network or real settings."""
from pathlib import Path
import collections
import hashlib
import itertools
import json
import os
import sys
import subprocess

UNSET = object()
OFF = object()


def option(value=UNSET, name=UNSET):
    return {k:v for k,v in (("value",value),("name",name)) if v is not UNSET}


def control(id, value=UNSET, choices=UNSET, kind="select"):
    return {"id":id,"control":{"type":kind,**{
        k:v for k,v in (("value",value),("options",choices)) if v is not UNSET
    }}}


def states(mode=UNSET, behavior=UNSET, opts=UNSET, behavior_choices=UNSET):
    before = [
        control("mode", "unusable", [option("unusable","not a select")], "slider"),
        control("unrelated", "untouched", [option("outside","other plugin")]),
    ]
    if mode is not OFF:
        before.extend([control("mode",mode,opts),
                       control("mode","duplicate-only",[option("duplicate-only","second selector")])])
    if behavior is not OFF:
        before.extend([control("behavior_mode",behavior,behavior_choices),
                       control("behavior_mode","duplicate-only",[option("duplicate-only","second selector")])])
    return before


class Case:
    def __init__(self, name, *, feature=True):
        self.name = name
        self.messages = []
        self.expect = []
        self.closes = []
        self.error = not feature
        features = ["widgets.picker.v3","surfaces.preview.v1","session.state_only.v1","widgets.badge_preview.v1"]
        if feature: features.append("session.settings.v1")
        self.send("hello", protocol=1, features=features)
    def send(self, kind, **fields):
        self.messages.append({"type":kind, **fields})
    def snapshot(self, settings, session="/A", context="window"):
        self.send("session_snapshot", context=context, session_dir=session,
                  state={"config":{"session_settings":settings}}, entries=[])
    def render(self, surface, view, *, session="/A", context="window", sequence=1):
        self.send("render", context=context, session_dir=session, surface=surface, view=view,
                  sequence=sequence)
    def action(self, action, value, expected=None, *, close=False, view="popup", sequence=1,
               session="/A", context="window"):
        self.send("action", view=view, action=action, value=value, sequence=sequence)
        if expected:
            id = f"setting-{len(self.expect)+1}"
            self.expect.append({"type":"set_session", "context":context, "view":view, "id":id,
                               "session_dir":session, "setting":{"id":action,"value":value}})
        if close:
            self.closes.append({"type":"close_popup","context":context})
    def failure(self, id, session="/A", context="window"):
        self.send("command_result", context=context, session_dir=session, id=id, error="fixture refused")


def generated():
    permission = [option("normal","Обычный"), option("next","Следующий"),
                  option(None,"Очистить"), option(5,"Число"), option({"custom":[0]},"Объект")]
    behavior = [option("_default","По умолчанию"), option("review","Ревью"), option("review","Дубль")]
    for mode, named_modes, has_behavior in itertools.product(
        [UNSET,None,"normal","future",5,{"custom":[0]}], [False,True], [False,True],
    ):
        opts = permission if named_modes else [option(p.get("value")) for p in permission]
        p = Case(f"matrix {mode!r} {named_modes} {has_behavior}")
        p.snapshot(states(mode, "_default", opts, behavior if has_behavior else behavior[:1]))
        p.render("badge","badge")
        p.render("popup","popup")
        p.action("mode","normal", mode != "normal", close=True)
        p.action("mode","normal", False, close=True)
        p.action("mode","next", True, close=True)
        p.action("mode","duplicate-only")
        p.action("behavior_mode","review", has_behavior, close=has_behavior)
        p.action("mode",None,True,close=True)
        p.action("mode",None,False,close=True)
        p.action("mode",5,True,close=True)
        p.action("mode",{"custom":[0]},True,close=True)
        p.action("mode",{"custom":[1]})
        p.action("unrelated","outside")
        p.render("badge","badge")
        yield p

    for options in (UNSET, None, {"bad":"shape"}, [], [option(), option(None,"second")],
                    [True, None, ["raw"]]):
        for mode in (OFF, UNSET, None, "normal"):
            p = Case(f"absence {options!r} {mode!r}")
            p.snapshot(states(mode,OFF,options))
            p.render("popup","popup")
            p.render("badge","badge")
            offered = mode is not OFF and isinstance(options,list) and bool(options)
            p.action("mode",None,offered,close=offered)
            p.action("mode",None,False,close=offered)
            p.action("mode","missing")
            yield p

    p = Case("shadowed and rejected null")
    p.snapshot(states(None,"_default",permission,behavior))
    p.render("popup","popup")
    p.render("badge","badge")
    p.action("mode",None,True,close=True)
    p.render("popup","peer",context="peer")
    p.snapshot(states("next","review",permission,behavior))
    p.action("mode",None,False,close=True)
    p.action("mode",None,False,close=True,view="peer",context="peer")
    p.snapshot(states(OFF,"review",permission,behavior))
    p.action("mode",None,False)
    p.snapshot(states("next","review",permission,behavior))
    p.failure("setting-1")
    p.action("mode",None,True,close=True)
    p.snapshot(states("normal","_default",permission,behavior),"/B","another")
    p.render("popup","separate",session="/B",context="another")
    p.action("mode","normal",False,close=True,view="separate",session="/B",context="another")
    p.action("mode",None,True,close=True,view="separate",session="/B",context="another")
    p.failure("setting-2", "/A", "window")
    p.action("mode",None,False,close=True,view="separate",session="/B",context="another")
    p.action("mode",None,True,close=True,view="peer",context="peer")
    yield p

    p = Case("baseline-only hidden selector still understands its own choice")
    p.snapshot(states("normal","review",permission,behavior[:1]))
    p.render("popup","popup")
    p.render("badge","badge")
    p.action("behavior_mode","_default",True,close=True)
    p.action("behavior_mode","review")
    yield p

    p = Case("feature refusal", feature=False)
    p.snapshot(states("normal","_default",permission,behavior))
    p.render("popup","popup")
    p.action("mode","next")
    p.action("mode","normal",False,close=True)
    yield p

    for scope in ("/A","/B"):
        p = Case("demo isolation "+scope)
        p.snapshot(states("normal","_default",permission,behavior),scope)
        p.render("preview","demo-left",session=scope)
        p.render("preview","demo-right",session=scope)
        p.render("popup","popup",session=scope)
        p.action("behavior_mode","review",view="demo-left")
        p.action("mode","plan",view="demo-left")
        p.action("mode","next",view="demo-left")
        p.action("mode",None,view="demo-right")
        p.action("behavior_mode","plan",view="demo-right")
        p.render("preview","demo-peer",session=scope)
        p.send("close", view="demo-left")
        p.render("preview","demo-left",session=scope)
        p.render("popup","demo-right",session=scope,sequence=2)
        p.action("mode","next",True,close=True,view="demo-right",session=scope,sequence=2)
        p.render("preview","demo-right",session=scope,sequence=3)
        yield p


def execute(exe, cases):
    digest = hashlib.sha256()
    counts = collections.Counter()
    payload_bytes = 0
    input_messages = 0
    for case in cases:
        data = "".join(json.dumps(m, ensure_ascii=False) + "\n" for m in case.messages).encode()
        input_messages += len(case.messages)
        done = subprocess.run([str(exe)], input=data, capture_output=True,
                              env={**os.environ,"TZ":"UTC"}, timeout=8)
        assert done.returncode == 0, (case.name, done.returncode, done.stderr)
        assert not done.stderr, (case.name, done.stderr)
        raw = done.stdout
        frames = [json.loads(line) for line in raw.splitlines()]
        writes = [x for x in frames if x["type"]=="set_session"]
        closes = [x for x in frames if x["type"]=="close_popup"]
        assert writes == case.expect, (case.name,writes,case.expect)
        assert closes == case.closes, (case.name,closes,case.closes)
        has_error = b"The client does not support session.settings.v1" in raw
        assert has_error == case.error, (case.name,has_error)
        if case.name.startswith("demo"):
            assert len([x for x in frames if x.get("view")=="demo-left"]) >= 4
        if len(frames) < 2: raise AssertionError(case.name)
        counts.update(x["type"] for x in frames)
        payload_bytes += len(raw)
        digest.update(raw)
    return input_messages, sum(counts.values()), payload_bytes, sorted(counts.items()), digest.hexdigest()


if __name__ == "__main__":
    cases = list(generated())
    print(f"{len(cases)} cases", flush=True)
    results = [execute(Path(e).resolve(),cases) for e in sys.argv[1:]]
    for r in results:
        print(*r)
    assert len(set(r[-1] for r in results)) == 1, results
