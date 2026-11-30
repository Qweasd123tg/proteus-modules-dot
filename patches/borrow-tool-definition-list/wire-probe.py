import json
import os
from pathlib import Path
import subprocess
import struct
import sys
import tempfile

def worker_frames(binary, work):
    settings = {"disabled":["disabled"], "packages":[]}
    attr = {"execution_id":"00000000-0000-0000-0000-000000000001", "agent":None}
    env = {**os.environ, "PROTEUS_HOME":str(work / "isolated-home")}
    with subprocess.Popen([binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, text=True, env=env) as worker:
        frames = {}
        def call(label, method, body, slot=None):
            ident = f"h:1:{len(frames)}"
            if slot:
                body = {"export":{"slot":slot,"module_id":"skills" if slot=="context_provider" else "skill_tool"},
                        "lineage":{"root_invocation_id":ident,"parent_invocation_id":None,"depth":0},
                        "params":body}
            worker.stdin.write(json.dumps({"jsonrpc":"2.0","id":ident,"method":method,"params":body})+"\n")
            worker.stdin.flush()
            raw = worker.stdout.readline()
            if not raw:
                raise RuntimeError(worker.stderr.read())
            frame = json.loads(raw)
            assert frame["id"] == ident, frame
            frames[label] = raw
            return frame
        call("initialize","initialize",{"protocol_version":"v3","component_id":"typed-skill-fixture",
             "exports":[{"slot":slot,"module_id":name,"contract_version":version,
                         "composition":"ordered_many","module_config":{},"host_features":[]}
                        for slot,name,version in [("context_provider","skills","v4"),("tool","skill_tool","v7")]]})
        def provide(label, provider="skills", skills=settings, cwd=str(work)):
            return call(label,"provide",
                        {"input":{"provider_id":provider,"task":{"text":"review","cwd":cwd},"metadata":None},
                         "attribution":attr,"skills":skills},"context_provider")
        definitions = call("tool_list", "list", None, "tool")["result"]["result"]
        assert len(definitions) == 1 and definitions[0]["spec"]["name"] == "skill"
        assert call("tool_list_again", "list", None, "tool")["result"]["result"] == definitions
        assert "tool list params must be null" in call(
            "invalid_list", "list", {}, "tool")["error"]["message"]

        chunk = provide("visible_skills")["result"]["result"][0]
        assert chunk["score"] == struct.unpack("!f", struct.pack("!f", 0.95))[0]
        assert chunk["metadata"]["skill_count"] == 2
        assert "<name>review</name>" in chunk["content"] and "Check &lt;diff&gt; &amp; тесты" in chunk["content"]
        assert "<name>disabled</name>" not in chunk["content"]
        assert "<name>user-only</name>" in chunk["content"]
        assert "Shadowed user copy" not in chunk["content"]
        empty = provide("all_disabled", skills={"disabled":["disabled","review","user-only"],"packages":[]})
        assert empty["result"]["result"][0]["metadata"]["skill_count"] == 0
        wrong = provide("wrong_provider", provider="other")
        assert "unexpected provider id 'other'" in wrong["error"]["message"]
        malformed = provide("malformed_wire", cwd=7)
        assert "invalid type" in malformed["error"]["message"]
        catalog = call("catalog","catalog",{"cwd":str(work),"skills":settings},"context_provider")
        skills = catalog["result"]["result"]["skills"]
        assert [(s["id"],s["enabled"],s["source"]) for s in skills] == [
            ("disabled",False,"project"),("review",True,"project"),("user-only",True,"user")]
        assert skills[1]["path"] == str(work/".proteus/skills/review/SKILL.md")
        def invoke(name):
            return call(f"tool_{name}","invoke",{
                "cwd":str(work),"attribution":attr,"skills":settings,
                "call":{"id":f"use-{name}","name":"skill","surface":"function",
                        "raw_arguments":None,"args":{"name":name}}},"tool")["result"]["result"]
        assert invoke("review")["output"] == "Review body with 🦀."
        assert not invoke("disabled")["ok"]
        assert invoke("user-only")["output"] == "User-only body."
        assert not invoke("missing")["ok"]
        worker.stdin.close()
        assert worker.wait(timeout=5) == 0, worker.stderr.read()
        return frames

def main(stock,patched):
    stock,patched = (str(Path(f).resolve()) for f in (stock,patched))
    with tempfile.TemporaryDirectory(prefix="proteus-skill-roots-") as tmp:
        work=Path(tmp)
        (work / ".git").mkdir()
        for name, description in [("review","Check <diff> & тесты"),("disabled","Never list this skill")]:
            directory=work/".proteus"/"skills"/name
            directory.mkdir(parents=True)
            (directory/"SKILL.md").write_text(f"---\nname: {name}\ndescription: {description}\n---\n\nReview body with 🦀.\n")
        for name, description, body in [
            ("review","Shadowed user copy","Must not win."),
            ("user-only","User-only skill","User-only body."),
        ]:
            directory=work/"isolated-home"/"skills"/name
            directory.mkdir(parents=True)
            (directory/"SKILL.md").write_text(
                f"---\nname: {name}\ndescription: {description}\n---\n\n{body}\n", encoding="utf-8")
        old,new = [worker_frames(bin,work) for bin in (stock,patched)]
        assert old==new, [(k, old[k],new[k]) for k in old if old[k]!=new[k]]
    print(f"{len(old)} byte-identical worker replies: {', '.join(old)}")

if __name__ == "__main__":
    main(*sys.argv[1:])
