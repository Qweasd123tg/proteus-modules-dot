from pathlib import Path
import ast
import subprocess

root = Path(__file__).resolve().parent
store=Path((root/"tmp-path").read_text().strip())/"store"
paths = ("scripts/test_check_licenses.py","scripts/test_release_proxy.py",
         "scripts/test_release_runtime_paths.py","scripts/test_release_portable_compatibility.py")
def page(tree, name):
    return subprocess.check_output(["git","-C",str(store),"show",f"{tree}:{name}"]).decode()
class Canonical(ast.NodeTransformer):
    def visit_Call(self, node):
        node=self.generic_visit(node)
        if (isinstance(node.func,ast.Name) and node.func.id=="load_file" and
                len(node.args)==2 and isinstance(node.args[0],ast.Constant) and
                node.args[0].value in ("_compatibility_metadata","_compatibility_paths")):
            name,fname=node.args
            assert isinstance(fname,ast.BinOp) and isinstance(fname.op,ast.Div)
            assert isinstance(fname.left,ast.Name) and fname.left.id=="HERE"
            assert [k.arg for k in node.keywords]==["register"]
            assert node.keywords[0].value.value is True
            return ast.Call(func=ast.Name(id="load",ctx=ast.Load()),args=[name,fname.right],keywords=[])
        return node
def tests(source):
    return [Canonical().visit(node) for node in ast.walk(ast.parse(source))
            if isinstance(node,ast.FunctionDef) and node.name.startswith("test_")]
for line in (root/"variants.tsv").read_text().splitlines():
    label,old,new=line.split("\t")
    method_count=assertion_count=0
    for path in paths:
        left,right=(tests(page(tree,path)) for tree in (old,new))
        assert [ast.dump(t) for t in left]==[ast.dump(t) for t in right],(label,path)
        method_count+=len(left)
        assertion_count+=sum(isinstance(n,ast.Assert) or
                             (isinstance(n,ast.Attribute) and n.attr.startswith("assert"))
                             for t in left for n in ast.walk(t))
    print(label,method_count,assertion_count)
