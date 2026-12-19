import json
import os
import select
import shutil
import subprocess
import sys
from pathlib import Path

stock, fixed, prepare, canonical = map(Path, sys.argv[1:5])
SOURCE = {"stock":stock.read_text(),"fixed":fixed.read_text(),
          "prepare":prepare.read_text(),"canonical":canonical.read_text()}
START = r'''
import json, sys, types
sources=json.loads(sys.argv[1])
for name in ("component_runtime","canonical_messages"):
    mod=types.ModuleType(name)
    mod.__file__ = "/fixture/examples/modules/"+name+".py"
    sys.modules[name]=mod
    exec(compile(sources[name],mod.__file__,"exec"),mod.__dict__)
name = "/fixture/examples/modules/context-preparation-process/prepare.py"
unit = {"__name__":"python_suffix_fixture","__file__":name}
exec(compile(sources["prepare"],name,"exec"),unit)
def initialize(raw):
    sys.stderr.write("fixture codecs:" + ":".join((sys.stdin.encoding,sys.stdout.encoding,sys.stderr.encoding)) + "\n")
    sys.stderr.flush()
    return unit["initialize"](raw)
sys.modules["component_runtime"].run_component(initialize,unit["invoke"])
'''
EXPORT={"slot":"hook","module_id":"python_suffix"}

def run(variant, locale, sentence, encoding=None):
    env={**os.environ,"LANG":locale,"LC_ALL":locale,"PYTHONUTF8":"0","PYTHONCOERCECLOCALE":"0"}
    if encoding:
        env["PYTHONIOENCODING"]=encoding
    else:
        env.pop("PYTHONIOENCODING",None)
    args={"component_runtime":SOURCE[variant],"canonical_messages":SOURCE["canonical"],
          "prepare":SOURCE["prepare"]}
    p=subprocess.Popen([sys.executable,"-B","-c",START,json.dumps(args)],
                        stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env)
    def send(obj,escaped=True):
        wire=(json.dumps({"jsonrpc":"2.0",**obj},ensure_ascii=escaped)+"\r\n").encode("utf-8")
        p.stdin.write(wire); p.stdin.flush()
    def receive(timeout=2):
        if not select.select([p.stdout],[],[],timeout)[0]:
            return None
        return p.stdout.readline()
    def get(id,text,escaped):
        user=lambda value: {"role":"User","parts":[{"scope":"conversation","payload":{"Text":{"text":value}}}]}
        messages=[user("ordinary previous message"),user(text)]
        prep={"messages":messages,"request":None,"token_estimate":100,"window_tokens":50,"reason":"test"}
        send({"id":id,"method":"hook.invoke","params":{
              "export":EXPORT,"lineage":{"root_invocation_id":id,"parent_invocation_id":None,"depth":0},
              "params":{"event":{"event":"before_context","input":prep,
                                 "output":{"messages":messages,"changed":False},"model_capabilities":None,"target":None},
                        "attribution":{},"cwd":"/tmp","conversation":None}}},escaped=escaped)
        return receive(0.75)
    def validate(frame,sentence):
        result=json.loads(frame.decode("utf-8"))
        action=result["result"]["result"]
        assert action["action"]=="context_preparation",result
        got=action["output"]["messages"][0]["parts"][0]["payload"]["Text"]["text"]
        assert got==sentence,got
    try:
        send({"id":"h:3:0","method":"initialize",
              "params":{"protocol_version":"proteus.component/v1","component_id":"fixture",
                        "exports":[{**EXPORT,"contract_version":"v1","composition":"ordered_many",
                                    "host_features":[],"module_config":{"trigger_messages":1,"retain_user_turns":1}}]}})
        initialized=json.loads(receive())
        assert initialized["result"]["exports"][0]["module_id"]=="python_suffix"
        diagnostic=p.stderr.readline().decode("ascii").strip()
        _,stdin,stdout,stderr=diagnostic.split(":")
        if variant=="fixed" or locale=="C.utf8":
            assert stdin==stdout=="utf-8",(diagnostic,variant)
            first=get("h:3:1",sentence,True)
            assert first is not None
            validate(first,sentence)
            validate(get("h:3:2","Русский / 中文 / 😀 \u2028",False),"Русский / 中文 / 😀 \u2028")
            p.stdin.close()
            assert p.wait(timeout=2)==0
            extra=p.stdout.read()
            assert not extra,extra
            total="two exact UTF-8 CRLF RPCs, EOF0"
        else:
            assert stdin==stdout==stderr and stdout!="utf-8",(diagnostic,variant)
            bad=get("h:3:1",sentence,True)
            if bad:
                try:
                    bad.decode("utf-8")
                except UnicodeDecodeError:
                    pass
                else:
                    raise AssertionError("stock unexpectedly emitted proper UTF-8")
                validate(bad.decode(stdout).encode("utf-8"),sentence)
                total="invalid UTF-8 on stdout"
            else:
                p.stdin.close()
                assert p.wait(timeout=2)==0
                assert b"UnicodeEncodeError" in p.stderr.read(),(locale,stdout)
                total="no terminal; UnicodeEncodeError in worker"
        print(variant,locale,diagnostic,total,flush=True)
        return stderr
    finally:
        if p.poll() is None:
            p.kill()
            p.wait(timeout=2)
        for stream in (p.stdin,p.stdout,p.stderr):
            stream.close()

if shutil.which("locale"):
    installed=set(subprocess.check_output(["locale","-a"],text=True).splitlines())
else:
    installed=set()
for locale,sentence,fallback in [
    ("C","Русский 😀",None),
    ("ru_RU","Русский текст","iso8859-5"),
    ("en_US","Résumé","iso8859-1"),
    ("zh_CN","中文笔记","gb2312"),
    ("C.utf8","Русский / 中文 / 😀","utf-8"),
]:
    codec=fallback if locale not in installed else None
    before=run("stock",locale,sentence,codec)
    after=run("fixed",locale,sentence,codec)
    assert before==after,(locale,before,after)

