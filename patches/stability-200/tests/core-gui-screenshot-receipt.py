"""Regression for the exact background GUI MCP bridge using a harmless helper."""
import argparse, base64, json, os, pathlib, subprocess, sys, tempfile

p = argparse.ArgumentParser()
p.add_argument("before")
p.add_argument("after")
p.add_argument("--anonymous", action="store_true", help="use anonymous fixture streams on a read-only Linux worker")
args = p.parse_args()
helper = r"""
import base64,json,os,sys,pathlib
mode=os.getenv("BGUITEST")
command,session,*args=sys.argv[1:]
assert session=="fixture-private"
if command=="windows":
    print(json.dumps([{"title":"synthetic window"}]))
    raise SystemExit(0)
assert command=="screenshot" and len(args)==2 and args[0]=="--path"
png=base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/l2YAAAAASUVORK5CYII=")
if os.getenv("BGUITEST_ANONYMOUS")!="1":
    photo=pathlib.Path(args[1])
    photo.write_bytes({"invalid_png":b"not.png","too_large":b"a"*(1024*1024+1)}.get(mode,png))
result={"width":1,"height":1,"coordinate_space":"output"}
if mode=="wrong_result": result=None
elif mode=="list_result": result=[result]
elif mode=="missing_width": del result["width"]
print(json.dumps(result),flush=True)
"""
bootstrap = r"""
from contextlib import nullcontext
import base64,io,os,pathlib,sys,tempfile
mode=os.environ["BGUITEST"]
png=base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/l2YAAAAASUVORK5CYII=")
tempfile.TemporaryDirectory=lambda **kwargs:nullcontext("/proteus-isolated-virtual-screenshot-fixture")
native_open=pathlib.Path.open
def fixture_open(path,*args,**kwargs):
    if str(path)=="/proteus-isolated-virtual-screenshot-fixture/capture.png":
        assert args==("rb",) and not kwargs
        data={"invalid_png":b"not.png","too_large":b"a"*(1024*1024+1)}.get(mode,png)
        return io.BytesIO(data)
    return native_open(path,*args,**kwargs)
pathlib.Path.open=fixture_open
source=pathlib.Path(sys.argv.pop(1))
exec(compile(source.read_bytes(),str(source),"exec"),{"__name__":"__main__","__file__":str(source)})
"""
def scenario(bridge,helper_file,mode):
    bridge=os.path.abspath(bridge)
    env=dict(os.environ,PROTEUS_BACKGROUND_GUI_SESSION="fixture-private",
        BGUITEST=mode,BGUITEST_ANONYMOUS="1" if args.anonymous else "0",PYTHONIOENCODING="utf-8")
    program=[sys.executable,"-B"]
    if args.anonymous: program+=["-c",bootstrap]
    program += [bridge,"--helper",str(helper_file)]
    requests=[
        {"id":1,"method":"tools/call","params":{"name":"screenshot","arguments":{}}},
        {"id":2,"method":"tools/list"},
        {"id":3,"method":"tools/call","params":{"name":"windows","arguments":{}}},
    ]
    result=subprocess.run(program,text=True,encoding="utf-8",timeout=4,capture_output=True,env=env,
        input="".join(json.dumps({"jsonrpc":"2.0",**x})+"\n" for x in requests))
    messages=[json.loads(line) for line in result.stdout.splitlines()]
    return result,messages

def check(helper_file):
    for trial in range(3):
        for mode in ["normal","wrong_result","list_result","missing_width","invalid_png","too_large"]:
            (old,old_msgs),(fixed,new_msgs)=(scenario(path,helper_file,mode) for path in (args.before,args.after))
            assert fixed.returncode==0 and not fixed.stderr,(mode,fixed)
            assert tuple(message["id"] for message in new_msgs)==(1,2,3)
            assert len(new_msgs[1]["result"]["tools"])>=4
            assert json.loads(new_msgs[2]["result"]["content"][0]["text"])==[{"title":"synthetic window"}]
            if mode in {"wrong_result","list_result"}:
                assert old.returncode==1 and not old_msgs and "TypeError" in old.stderr,(mode,old)
                first=new_msgs[0]["result"]
                assert first=={"content":[{"type":"text","text":"background-gui did not return screenshot metadata"}],"isError":True}
            else:
                assert old.returncode==0 and not old.stderr,(mode,old)
                assert old_msgs==new_msgs
                if mode=="normal":
                    assert new_msgs[0]["result"]["content"][1]["mimeType"]=="image/png"
                    assert base64.b64decode(new_msgs[0]["result"]["content"][1]["data"]).startswith(b"\x89PNG")
                else:
                    assert new_msgs[0]["result"]["isError"]
        print("six before / fixed bridge subprocess pairs passed")

if args.anonymous:
    fd=os.memfd_create("synthetic-gui-helper")
    os.write(fd,helper.encode("utf-8"))
    check(f"/proc/{os.getpid()}/fd/{fd}")
else:
    with tempfile.TemporaryDirectory(prefix="proteus-bgui-metadata-") as temporary:
        helper_path=pathlib.Path(temporary)/"helper.py"
        helper_path.write_text(helper,encoding="utf-8")
        check(str(helper_path))
