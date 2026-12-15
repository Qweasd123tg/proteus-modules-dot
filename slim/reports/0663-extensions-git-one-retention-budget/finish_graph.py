"""Use on a disposable tree after the unmodified tests/wire.py has passed."""
from pathlib import Path

src = Path("tests/wire.py")
old = '                    process.send({"type":"close","view":"pending-graph"})'
extra = '''                    process.wait(lambda m:m.get("view")=="pending-graph" and m["type"]=="view"
                                  and any(n.get("action")=="close_commit_details" for n in walk(m["root"]))
                                  and not any(n["type"]=="loading" for n in walk(m["root"])))
'''
code = src.read_text()
assert code.count(old) == 1
src.with_name("finish_graph_wire.py").write_text(code.replace(old, extra + old))
