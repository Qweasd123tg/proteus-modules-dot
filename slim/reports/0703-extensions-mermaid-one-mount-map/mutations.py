"""Check that deliberate cache faults trip the independent oracle. No original writes."""
from pathlib import Path
import os, subprocess, sys, tempfile

changes={
    "skip-rebind": ("if !Weak::ptr_eq(current, &mount) {","if false {"),
    "forget-promote": ("self.entries.push_back(entry);\n            return", "self.entries.push_front(entry);\n            return"),
    "drop-live-views-on-eviction": ("!self.mounts.is_empty()", "!self.entries.is_empty()"),
    "premature-release": ("Rc::weak_count(&entry.leases) != 0", "Rc::weak_count(&entry.leases) > 1"),
    "stale-root-on-failed-replace": ("self.closed(view);", ""),
    "exclude-exact-limit": ("counter.0 > MAX_BYTES","counter.0 >= MAX_BYTES"),
    "retain-extra-diagram": ("self.entries.len() > MAX_ENTRIES", "self.entries.len() > MAX_ENTRIES+1"),
    "retain-unowned": ("Rc::weak_count(&entry.leases) != 0", "true"),
}
cache=Path("packages/mermaid-render/src/cache.rs")
source=(Path(sys.argv[1])/cache).read_text()
probe=Path(__file__).resolve().with_name("probe.sh")
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)/"sample"
    (root/cache).parent.mkdir(parents=True)
    for name,(old,new) in [*changes.items(),("control",("struct Entry","struct Entry"))]:
        assert source.count(old)==1,(name,old)
        (root/cache).write_text(source.replace(old,new))
        result=subprocess.run(["bash",str(probe),str(root)],env=dict(os.environ,OUT=tmp),
                   capture_output=True,timeout=45)
        if name=="control":
            assert result.returncode==0,result.stderr
            assert len((Path(tmp)/"sample-trace.txt").read_text().splitlines())==20987
        else:
            assert result.returncode!=0 and b"panicked at" in result.stderr and b"trace.rs" in result.stderr,(name,result.stderr)
        print(name,"ok",flush=True)
