import sys

def cfg(files,top,side,roles):
    def component(slot,mod):
        return {"command":sys.executable,"args":["-B",str(top/"worker.py")],"exports":{slot:{mod:{}}}}
    return {"active_provider":"fake","providers":{"fake":{"provider":"fake","model":"fake-tool-model"}},
        "modules":{"workflow":side,"policy":"closed","session_storage":"jsonl"},
        "components":{"w":component("workflow",side),"p":component("policy","closed"),
             "ref":{"command":str(files["reference"]),"exports":{"model":{"fake":{}}}},
             "storage":{"command":str(files["storage"]),"exports":{"session_storage":{"jsonl":{}}}}},
        "module_config":{"model":{"fake":{"implementation":"fake"}}},
        "event_log":{"path":str(top/(side+"-events.jsonl"))},
        "agent_control":{"binary":str(top/"child_exec.py"),"max_parallel":1,"max_depth":2,
                         "max_idle_processes":0,"surface":"task","roles":roles}}
