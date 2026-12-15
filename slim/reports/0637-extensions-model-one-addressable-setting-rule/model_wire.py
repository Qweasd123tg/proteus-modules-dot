"""Exercise the real Model extension without a server or provider. Raw protocol on stdout."""
import itertools, json, os, subprocess, sys, tempfile
from pathlib import Path

pkg = Path(sys.argv[1]).resolve()
spec = json.loads((pkg / "extension.json").read_text())
reserved = {"model", "reasoning_effort", "mode", "behavior_mode"}
choices = [None, "a", "b", {"vendor": [1, 2]}, 11]
other = "org.example/Выбор:β"

def setting(key, label, current="a", kind="select"):
    return {"id": key, "name": label, "control": {"type": kind, "value": current,
        "options": [{"name": label + str(i), "value": v} for i, v in enumerate(choices)]}}

def check_controls(root, extras, draft):
    expected, selected = [], dict(draft)
    for row in extras:
        key, control = row["id"], row["control"]
        current = selected.setdefault(key, control["value"])
        expected.append({"type": "select", "action": "setting:" + key, "id": key,
                         "label": row["name"], "options": [
                             {"label": opt["name"], "value": opt["value"],
                              "selected": opt["value"] == current} for opt in control["options"]]})
    actual = [x for x in root["children"] if x.get("type") == "select"]
    assert actual == expected, (actual, expected)

def run(rows, key, enhanced, folder):
    options = list(spec["required_features"])
    if enhanced:
        options += ["widgets.picker.v4", "widgets.steps.state.v1", "widgets.popup_layout.v1"]
    ctx = {"session_dir": "/fixture", "context": "probe"}
    config = {"session_settings": rows}
    data = [
        {"type": "hello", "protocol": 1, "features": options, "workspace": "/workspace"},
        {"type": "session_snapshot", **ctx, "state": {"config": config}, "entries": []},
        {"type": "render", **ctx, "surface": "popup", "view": "p"},
        {"type": "render", **ctx, "surface": "badge", "view": "b"},
    ]
    def action(n, name, value):
        data.append({"type":"action", "view":"p", "action":name, "value":value, "sequence":n})
    def ack(n, **fields):
        data.append({"type":"command_result", **ctx, "id":f"setting-{n}", **fields})
    extras = [row for row in rows if isinstance(row.get("id"), str)
              and row["id"] not in reserved and row["control"]["type"] == "select"]
    allowed = any(row["id"] == key for row in extras)
    action(1, "setting:" + key, None)
    action(2, "model", "next")
    action(3, "setting:" + key, 11)
    ack(1+allowed, error="refused")
    if allowed:
        ack(1, config=config)
    action(4, "setting:" + key, choices[3])
    result = subprocess.run(spec["command"], cwd=pkg, env=dict(os.environ, XDG_CONFIG_HOME=folder),
        input=b"".join((json.dumps(m, ensure_ascii=False)+"\n").encode() for m in data),
        timeout=8, check=True, capture_output=True)
    assert not result.stderr, result.stderr
    frames = [json.loads(line) for line in result.stdout.splitlines()]
    commands = [m for m in frames if m["type"] == "set_session"]
    expected = [{"id": "model", "value": "next"}]
    if allowed:
        expected = [{"id":key, "value":None}, *expected, {"id":key, "value":choices[3]}]
    assert [m["setting"] for m in commands] == expected, (rows, key, commands, expected)
    assert all(m["context"] == "probe" and m["session_dir"] == "/fixture" and
               m["id"] == f"setting-{n}" and m["view"] == "p"
               for n, m in enumerate(commands, 1))
    popups = [m for m in frames if m["type"] == "view"]
    badges = [m for m in frames if m["type"] == "badge"]
    assert [m["sequence"] for m in popups] == [0,1,2,3,3] + ([3] if allowed else []) + [4]
    assert len(badges) == len(popups)
    assert badges[0]["hidden"] == (not extras and not any(
        r.get("id") in ("model", "reasoning_effort") and r["control"]["type"] == "select"
        for r in rows))
    draft = {key:None} if allowed else {}
    check_controls(popups[0]["root"], extras, {})
    check_controls(popups[1]["root"], extras, draft)
    for popup in popups[2:4]:
        check_controls(popup["root"], [], {})
    check_controls(popups[4]["root"], extras, draft)
    if allowed:
        check_controls(popups[5]["root"], extras, {})
    check_controls(popups[-1]["root"], extras, {key:choices[3]} if allowed else {})
    sys.stdout.buffer.write(result.stdout)
    return allowed, len(frames), len(commands)

missing = setting(None, "missing")
del missing["id"]
invalid = [missing, setting(None, "null"), setting(7, "numeric"), setting("x", "range", kind="slider")]
cases = [
    [], invalid, [setting("x","first")], [setting("","empty")], [setting(other,"unicode",11)],
    [*invalid, setting("","real"),setting("","again","b")],
    [setting("x","A"),setting("x","B","b")], [setting("x","B","b"),setting("x","A")],
    [setting("x","A"), setting("","empty"), setting(other,"y",11), setting("x","B","b")],
    [setting("mode","mode"),setting("behavior_mode","behavior")],
    [setting("model","model")], [setting("reasoning_effort","effort")],
    [setting("model","model"),setting("mode","mode"),setting("x","extra")],
    [setting("reasoning_effort","effort"),setting("","ok"),setting(other,"y","b")],
    [setting("mode","mode"),setting("behavior_mode","behavior"), *invalid,
     setting(other,"head",choices[3]),setting("x","first"),setting(other,"tail","a")],
    [setting("x","first"),*[setting(str(i),"u"+str(i)) for i in range(16)],setting("x","last","b")]
]
with tempfile.TemporaryDirectory() as tmp:
    runs = [run(rows,key,features,tmp) for rows,key,features in itertools.product(
        cases, ["","x",other,"ghost","model","reasoning_effort","mode","behavior_mode"], [0,1])]
print(f"cases={len(runs)}, allowed={sum(row[0] for row in runs)}, "
      f"frames={sum(row[1] for row in runs)}, writes={sum(row[2] for row in runs)}",file=sys.stderr)
