"""Strategy A: wait for each task result before dispatching the next."""
from component_runtime import run_component
from support import initialize,denied,finish,make

def invoke(c,method,p):
    assert method=="run"
    t=p["task"]
    denied(c,t)
    calls=[]
    outputs=[]
    for label in ("amber","blue"):
        call=make(label)
        calls.append(call)
        outputs.append(c.host_call("host.tools.execute",{"task":t,"call":call}))
    return finish(c,t,calls,outputs)

if __name__=="__main__":
    run_component(lambda p:initialize(p,"serial"),invoke)
