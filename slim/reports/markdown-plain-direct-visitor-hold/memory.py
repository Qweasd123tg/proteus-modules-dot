"""Observe maxrss in separate real workers with matched synthetic plain inputs."""
import hashlib, json, statistics, subprocess, sys
from pathlib import Path
from wire import HELLO, packet, render


def run(launcher, binary, payload):
    completed=subprocess.run([launcher,binary], input=payload, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, check=True, timeout=20)
    assert len(completed.stdout)>1024 and json.loads(completed.stdout)["type"]=="view"
    return (int(completed.stderr.strip()), hashlib.sha256(completed.stdout).hexdigest())


def main():
    launcher,*binaries=[str(Path(a).resolve()) for a in sys.argv[1:]]
    assert len(binaries)==2
    result={}
    sparse=lambda n: "https://one.example/a\n\n"+("α/plain&.\n"*(n//10))+"\n\nhttp://two.example/ω"
    dense=lambda n: " ".join("https://dense.example/i=%d&z=1" % i for i in range(n))
    for name,source in [
        ("control", "literal&" * 512),
        ("sparse-256k", sparse(256*1024)),
        ("sparse-1m", sparse(1024*1024)),
        ("dense-2k", dense(2048)),
        ("dense-8k", dense(8192)),
        ("dense-16k", dense(16384)),
        ("one-link-256k", " #\tα&"*(256*1024//7)+" http://a.example/a"),
        ("sparse-two-dense-blocks", dense(8192)+"\n\n"+("literal&\n"*15000)+"\n\n"+dense(8192)),
    ]:
        payload=packet(HELLO)+packet(render("probe",source,1))
        observations=[[],[]]
        checks=set()
        for i in range(4):
            for variant in (range(2) if i%2==0 else reversed(range(2))):
                peak,digest=run(launcher,binaries[variant],payload)
                observations[variant].append(peak)
                checks.add(digest)
        assert len(checks)==1,(name,checks)
        result[name]={"source_bytes":len(source.encode()),"maxrss_kib":observations,
                      "median_kib":[statistics.median(row) for row in observations],
                      "wire_sha256":checks.pop()}
    print(json.dumps(result,indent=2,sort_keys=True))
if __name__=="__main__":
    main()
