"""Check all 5! orders without modifying the source repository or its index.

python3 -B verify-order.py EXTENSIONS_GIT PATCH1 PATCH2 PATCH3 PATCH4 PATCH5
"""
from itertools import permutations
import os
from pathlib import Path
import subprocess
import sys
import tempfile

base="80417ab0cb8dd26dbea1f21d3622b93769138e01"
expected="abce494ccdccef3fc10409040bd7548a0c645c03"
src,*patches=[Path(s).resolve() for s in sys.argv[1:]]
assert len(patches)==5 and len(set(patches))==5
objects=subprocess.check_output(["git","rev-parse","--path-format=absolute","--git-path","objects"],
                                cwd=src,text=True).strip()
with tempfile.TemporaryDirectory(prefix="verify-orders-") as directory:
    root=Path(directory)
    (root/"objects").mkdir()
    env=dict(os.environ,GIT_INDEX_FILE=str(root/"index"),GIT_OBJECT_DIRECTORY=str(root/"objects"),
             GIT_ALTERNATE_OBJECT_DIRECTORIES=objects)

    def git(*args):
        return subprocess.check_output(["git",*args],cwd=src,env=env,text=True).strip()

    stock=git("rev-parse",base+"^{tree}")
    git("read-tree",base)
    for i,files in enumerate(permutations(patches),1):
        git("apply","--cached","--whitespace=error-all",*files)
        assert git("write-tree")==expected
        git("apply","--cached","--whitespace=error-all","-R",*reversed(files))
        assert git("write-tree")==stock
    print(i,"orders applying all five exactly ->",expected)
    print(i,"orders reversing all five exactly ->",stock)
