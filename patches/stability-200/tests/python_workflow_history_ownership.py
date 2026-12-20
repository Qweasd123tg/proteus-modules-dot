"""Workflow worker checkpoint ownership regression over real Python SDK stdio."""
import argparse, json, os, pathlib, selectors, subprocess, sys, time

parser = argparse.ArgumentParser()
parser.add_argument("old")
parser.add_argument("new")
parser.add_argument("runtime")
parser.add_argument("canonical")
parser.add_argument("checkpoint")
parser.add_argument("--cancel-second", action="store_true")
args = parser.parse_args()
wrap = r"""
import gc, pathlib, sys, time, tracemalloc, types
for name, path in zip(('component_runtime', 'canonical_messages', 'checkpoint'), sys.argv[2:]):
    module = types.ModuleType(name)
    sys.modules[name] = module
    exec(compile(pathlib.Path(path).read_text(), path, 'exec'), module.__dict__)
import component_runtime
old = component_runtime.InvocationContext.host_call
def observe(self, method, params):
    if method == 'host.tools.execute_batch':
        time.sleep(0.05)
        gc.collect()
        print('OWNED',tracemalloc.get_traced_memory()[0],file=sys.stderr,flush=True)
    return old(self, method, params)
component_runtime.InvocationContext.host_call = observe
tracemalloc.start()
source = pathlib.Path(sys.argv[1])
exec(compile(source.read_text(),str(source),'exec'), {'__name__':'__main__','__file__':'/fixture/examples/modules/agent-worker/agent.py'})
"""
payload = "normal historical log retained in history\n" * 68000
export = {"slot":"workflow","module_id":"python_agent_loop"}
rkeys = "execution_id conversation model_ref instructions intent continuation permission_mode reasoning max_input_tokens model_context interrupted_turns model_timeout_ms context_timeout_ms workflow_timeout_ms".split()
def message(i, role, typ, body, binding=None):
    return {"id":f"00000000-0000-0000-0000-{i:012}", "role":role,
        "parts":[{"part_id":f"00000001-0000-0000-0000-{i:012}",
          "provenance":{"User":"user", "Assistant":"model", "Tool":"tool"}[role],
          "scope":"conversation","payload":{typ:body}}],
        "name":None, "tool_call_id":binding, "metadata":None}

def run(worker):
    proc = subprocess.Popen([sys.executable, "-B", "-c", wrap, worker, args.runtime,
        args.canonical, args.checkpoint], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, env=dict(os.environ,PYTHONIOENCODING="utf-8"))
    poll = selectors.DefaultSelector()
    pending = b""
    deadline = time.monotonic() + 15
    poll.register(proc.stdout, selectors.EVENT_READ)
    def send(id=None, **fields):
        frame = {"jsonrpc":"2.0", **fields}
        if id is not None: frame["id"]=id
        proc.stdin.write(json.dumps(frame, separators=(",",":")).encode()+b"\n")
        proc.stdin.flush()
    def receive():
        nonlocal pending
        while b"\n" not in pending:
            assert poll.select(max(0, deadline - time.monotonic())), "stdout timeout"
            chunk = os.read(proc.stdout.fileno(), 1 << 19)
            assert chunk, ("early EOF",proc.stderr.read().decode())
            pending += chunk
        line, pending = pending.split(b"\n", 1)
        return json.loads(line)
    owned_history = [message(1,"User","Text",{"text":payload}),
        message(2,"Assistant","Text",{"text":"finished before"}),
        message(3,"User","Text",{"text":"check two files"})]
    progress = []
    rounds=0
    calls_seen=[]
    events=[]
    try:
        send("h:1:0",method="initialize",params={"protocol_version":"proteus.component/v1",
            "component_id":"workflow-memory-fixture","exports":[{**export, "contract_version":"v1",
                "composition":"select_one","module_config":{},"host_features":[]}]})
        assert receive()["result"]["exports"][0]["module_id"] == export["module_id"]
        runtime = dict.fromkeys(rkeys)
        runtime.update(conversation={"session_id":"s","thread_id":"t","turn_id":"v"},
            model_ref={"provider":"fixture","model":"fixture"},instructions=[],interrupted_turns=[])
        send("h:1:1",method="run",params={"export":export,
            "lineage":{"root_invocation_id":"h:1:1","parent_invocation_id":None,"depth":0},
            "params":{"task":{"text":"check two files","cwd":"/work"},"history":owned_history,"runtime":runtime}})
        for count in range(35):
            frame=receive()
            if "method" not in frame:
                assert frame["id"] == "h:1:1", frame
                if args.cancel_second:
                    assert frame["error"]["code"] == -32800, frame
                else:
                    assert frame["result"]["status"] == "success", frame
                    result=frame["result"]["result"]
                    assert result["output"]["text"] == "done"
                    assert result["output"]["metadata"]["tool_rounds"] == 2
                    assert result["new_messages"] == progress
                break
            method=frame["method"]
            p=frame["params"]["params"]
            if method == "host.runtime.status":
                result={"cancelled":False,"queued_user_messages":[]}
            elif method == "host.events.emit":
                events.extend(p["event"])
                result={}
            elif method == "host.context.build":
                result={"chunks":[]}
            elif method == "host.tools.select":
                result={"output":{"tools":[{"name":"read_file"}]},"candidates":[]}
            elif method == "host.model.stream.start":
                assert p["request"]["messages"] == owned_history + progress
                result={"stream_id": str(rounds)}
            elif method == "host.model.stream.next":
                assert p=={"stream_id":str(rounds)}
                if rounds < 2:
                    call={"id":f"c{rounds}","name":"read_file","arguments":{"path":f"file-{rounds}.txt"}}
                    assistant=message(10+rounds,"Assistant","ToolCall",{"call":call})
                    rr={"messages":[assistant],"tool_calls":[call],"finish_reason":"ToolCalls",
                        "usage":None,"end_turn":False,"provider_metadata":None}
                else:
                    call=None
                    assistant=message(12,"Assistant","Text",{"text":"done"})
                    rr={"messages":[assistant],"tool_calls":[],"finish_reason":"Stop",
                        "usage":None,"end_turn":True,"provider_metadata":None}
                progress.append(assistant)
                result={"type":"response","response":rr}
                rounds+=1
            elif method == "host.history.checkpoint":
                assert p["history"] == {"new_messages":progress,"history_replacement":None,"compactions":[]}
                if call:
                    binding=p["tool_results"][0]
                    assert len(p["tool_results"]) == 1 and binding["execution_call"] == call
                else:
                    assert not p["tool_results"]
                result={"history":p["history"],"messages":owned_history+progress,"revision":rounds}
            elif method == "host.tools.execute_batch":
                assert p["calls"] == [call]
                calls_seen.append(call["id"])
                if args.cancel_second and rounds == 2:
                    send(method="$/cancelRequest",params={"invocation_id":"h:1:1","cause":"user"})
                    send(frame["id"],error={"code":-32800,"message":"synthetic tool canceled"})
                    continue
                tool_result={"call_id": call["id"],"content":"ordinary fixture output"}
                msg=message(20+rounds,"Tool","ToolResult",{"result":tool_result},call["id"])
                msg["id"]=binding["message_id"]
                msg["parts"][0]["part_id"]=binding["part_id"]
                progress.append(msg)
                result=[tool_result]
            else:
                raise AssertionError(method)
            send(frame["id"],result=result)
        else:
            raise AssertionError("no terminal")
        assert calls_seen == ["c0","c1"]
        assert events.count("TurnFinished") == (0 if args.cancel_second else 1)
        proc.stdin.close()
        assert proc.wait(3)==0
        report=proc.stderr.read().decode().splitlines()
        measurements=[int(row.split()[1]) for row in report if row.startswith("OWNED ")]
        assert len(measurements)==2, report
        return measurements
    finally:
        poll.close()
        if proc.poll() is None:
            proc.kill()
            proc.wait(2)

for trial in range(3):
    old,new=run(args.old),run(args.new)
    print("retained Python bytes before each tool batch (old/new):",old,new)
    # First request shares the initial invocation graph; we claim no change there.
    assert abs(old[0]-new[0]) < 128000
    # After the first fresh checkpoint each succeeding reply decodes its own graph.
    assert old[1]-new[1] >= len(payload)-128000
