import os, runpy, sys, tempfile
from pathlib import Path

before, after, support = map(lambda p:Path(p).resolve(),sys.argv[1:])
sys.path.insert(0,str(support))
class Context:
    def ensure_active(self): pass
    def on_cancel(self, fn): pass

with tempfile.TemporaryDirectory() as tmp:
    fixture=Path(tmp,"fixture-tgrep")
    fixture.write_text(r"""#!/usr/bin/env python3
import json, os, sys
query=sys.argv[-2]
if query=="ok":
    print(json.dumps({"type":"match","data":{"path":{"text":"./found.txt"},"lines":{"text":"sample\n"},"line_number":2}}))
elif query=="legacy":
    os.write(2,b"cannot read legacy-\xff.txt\n")
    sys.exit(2)
else:
    sys.stderr.write("ordinary failure\n")
    sys.exit(2)
""")
    fixture.chmod(0o755)
    for _ in range(3):
        for fixed,script in enumerate((before, after)):
            ns=runpy.run_path(script)
            for case in ("ok","ordinary","legacy"):
                args=ns["validate_args"]({"query":case})
                try:
                    chunks, limited=ns["search"](args,tmp,{"binary":str(fixture)},Context())
                except UnicodeDecodeError:
                    assert case=="legacy" and not fixed
                except RuntimeError as error:
                    assert case!="ok" and (fixed or case!="legacy")
                    expected="cannot read legacy-�.txt" if case=="legacy" else "ordinary failure"
                    assert str(error)==f"tgrep exited with status 2: {expected}"
                else:
                    assert case=="ok" and not limited and chunks[0]["content"]=="sample"
            assert not ns["_active"]
print("9 paired real tgrep-facing subprocesses: ordinary result/error parity; original status and useful diagnostic survive legacy bytes")
