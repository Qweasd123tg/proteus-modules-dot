#!/usr/bin/env python3
"""Compare only ordinary supported v7 cases on four sealed host/author pairs."""
import hashlib, json, shutil, sys, tempfile
from pathlib import Path
assert __debug__, "use Python without -O"
helper=Path(__file__).with_name("p3_host_gate.py")
assert hashlib.sha256(helper.read_bytes()).hexdigest()=="330705d579c82929a0608df4d572802dc05515a2af1f098ee503694d34deb248"
from p3_host_gate import mk, run, sha

def main():
    assert len(sys.argv)==10,"PRE_HOST PRE_HOST_SHA PRE_WORKER PRE_WORKER_SHA POST_HOST POST_HOST_SHA POST_WORKER POST_WORKER_SHA SCRATCH"
    roles=("pre-host","pre-worker","post-host","post-worker")
    pins={key:(Path(sys.argv[i]).resolve(strict=True),sys.argv[i+1]) for key,i in zip(roles,(1,3,5,7))}
    assert len({p for p,h in pins.values()})==4
    assert all(sha(p)==h for p,h in pins.values())
    scratch=Path(sys.argv[9]).resolve(strict=True)
    assert shutil.disk_usage(scratch).free>=2**31 and shutil.disk_usage("/tmp").free>=536*2**20
    cases={}
    with tempfile.TemporaryDirectory(prefix="06a-native-pairs-",dir=scratch) as area:
        for h in ("pre","post"):
            for w in ("pre","post"):
                label=h+"-"+w
                cases[label]={case:run(pins[h+"-host"][0],pins[w+"-worker"][0],case,mk(Path(area)/(label+"-"+case))) for case in ("list","ok","domain_error")}
    assert all(row==cases["pre-pre"] for row in cases.values())
    assert all(sha(p)==h for p,h in pins.values())
    print(json.dumps({"binaries":{key:pin[1] for key,pin in pins.items()},"cases":cases},indent=2,sort_keys=True))

if __name__=="__main__":
    main()
