"""Strategy B: dispatch both authorized requests as one parallel-eligible batch."""
from component_runtime import run_component
from support import initialize,denied,finish,make

def invoke(c,method,p):
    assert method=="run"
    t=p["task"]
    denied(c,t)
    calls=[make("amber"),make("blue")]
    results=c.host_call("host.tools.execute_batch",{"task":t,"calls":calls})
    return finish(c,t,calls,results)

if __name__=="__main__":
    run_component(lambda p:initialize(p,"parallel"),invoke)
