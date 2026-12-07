#!/usr/bin/env python3
"""Verify the seven production patches after 05f, then optionally apply them."""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile

PIN = "fc2f2a730b805b81cb1947b9abe5c669be5ef5e569b91decf5509e00eb2819cc"
TREES = {
    "core": ("3275258e8e061b4217f98dfbb28e4c2e8188773f", "9625403345a8c47dd06a4f62945102ddbae35401", 2),
    "modules": ("6cf48a4b350cc1eb0f31abb48cb6002f319685bb", "577802b1cde365cfd66a755b64bc67ef6e8ba1e3", 5),
}

def git(repo, *args, index=None, data=None):
    env = {k:v for k,v in os.environ.items() if not k.startswith("GIT_")}
    if index is not None:
        env["GIT_INDEX_FILE"] = str(index)
    return subprocess.run(["git", "-C", str(repo), *args], env=env, input=data,
                          stdout=subprocess.PIPE, check=True).stdout.strip().decode()

def require(ok, msg):
    if not ok:
        raise SystemExit(msg)

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for k in ("core", "modules", "patch_root", "scratch"):
        ap.add_argument("--" + k.replace("_", "-"), required=True, type=Path)
    ap.add_argument("--apply", action="store_true", help="apply only after checking both trees")
    a = ap.parse_args()
    root = a.patch_root.resolve(strict=True)
    repos = {k:getattr(a,k).resolve(strict=True) for k in TREES}
    require(len({root, *repos.values()}) == 3, "use three distinct directories")
    for p in repos.values():
        require(Path(git(p, "rev-parse", "--show-toplevel")).resolve() == p,
                "point at a standalone worktree root")
    series = Path(__file__).with_name("series.tsv").read_bytes()
    require(hashlib.sha256(series).hexdigest() == PIN, "series.tsv seal mismatch")
    steps = {k:[] for k in TREES}
    for line in series.decode().splitlines():
        name, before, after, digest, rel = line.split("\t")
        origin = (root / rel).resolve(strict=True)
        require(origin.is_relative_to(root), "patch source escaped checkout")
        patch = origin.read_bytes()
        require(hashlib.sha256(patch).hexdigest()==digest, "wrong bytes: "+rel)
        steps[name].append((before,after,patch))
    def preflight():
        for name,p in repos.items():
            require(git(p,"write-tree")==TREES[name][0] and
                    git(p,"diff","--name-only","--ignore-submodules=none") == "" and
                    git(p,"ls-files","--others","--exclude-standard") == "",
                    "start from exact staged 05f/0013 before Cargo setup: "+name)
    if a.apply:
        preflight()
    with tempfile.TemporaryDirectory(dir=a.scratch.resolve(strict=True),prefix="05m-index-") as tmp:
        for name, repo in repos.items():
            base, final, count = TREES[name]
            require(len(steps[name])==count,"wrong patch count: "+name)
            idx=Path(tmp)/name
            git(repo,"read-tree",base,index=idx)
            for before,after,patch in steps[name]:
                require(git(repo,"write-tree",index=idx)==before,"wrong predecessor: "+name)
                git(repo,"apply","--cached","--whitespace=error-all","-",index=idx,data=patch)
                require(git(repo,"write-tree",index=idx)==after,"wrong resulting tree: "+name)
            require(git(repo,"write-tree",index=idx)==final,"wrong final tree: "+name)
            for before,after,patch in reversed(steps[name]):
                require(git(repo,"write-tree",index=idx)==after,"wrong reverse predecessor: "+name)
                git(repo,"apply","--cached","--reverse","--whitespace=error-all","-",index=idx,data=patch)
                require(git(repo,"write-tree",index=idx)==before,"wrong restored tree: "+name)
            require(git(repo,"write-tree",index=idx)==base,"wrong restored base: "+name)
            print(f"{name}: {count} strict forward/reverse steps -> {final}")
    if a.apply:
        preflight()
        for name,repo in repos.items():
            for before,after,patch in steps[name]:
                require(git(repo,"write-tree")==before,"staged tree changed before apply: "+name)
                git(repo,"apply","--index","--whitespace=error-all","-",data=patch)
                require(git(repo,"write-tree")==after,"wrong staged tree: "+name)

if __name__=="__main__":
    main()
