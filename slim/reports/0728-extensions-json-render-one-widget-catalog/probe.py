"""Compile private catalog from exact sources; optional stricter synthetic mutants."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
from wire import fixtures,test

report=Path(__file__).resolve().parent
mode=sys.argv[1]
work,tree=map(lambda p:Path(p).resolve(),sys.argv[2:])
source=tree/"packages/json-render/src"
work.mkdir(parents=True,exist_ok=True)
files=("catalog.rs","catalog/element_tree.rs","catalog/svg_size.rs")
for rel in files:
    out=work/rel
    out.parent.mkdir(exist_ok=True)
    shutil.copyfile(source/rel,out)
main=work/"main.rs"
main.write_text(((report/"cost.rs") if mode=="cost" else (source/"main.rs")).read_text())
deps=Path(os.environ["CARGO_TARGET_DIR"])/"debug"
packages=["proteus_extension","anyhow","serde_json","roxmltree"]
libs={crate:next(deps.rglob(f"lib{crate}-*.rlib")) for crate in packages}
test_sdk=os.environ.get("SDK")
if test_sdk:
    libs["proteus_extension"]=Path(test_sdk)
elif mode=="mutations":
    got=list(deps.rglob("libproteus_extension-63d44ae69046104a.rlib"))
    if got:
        libs["proteus_extension"]=got[0]
link_paths={p.parent for kind in ("*.rlib","*.so","*.rmeta") for p in deps.rglob(kind)}
binary=work/"probe"
def build(optimized=False):
    subprocess.run(["rustc","--edition=2024","-Awarnings",*(["-O"] if optimized else []),
           *[arg for crate,p in libs.items() for arg in ("--extern",f"{crate}={p}")],
           *[arg for p in sorted(link_paths) for arg in ("-L",f"dependency={p}")],
           str(main), "-o", str(binary)],check=True)

if mode=="cost":
    build(True)
    subprocess.run([str(binary)],check=True)
    raise SystemExit(0)

assert mode=="mutations",mode
cases=list(fixtures())
def outcome():
    return tuple(test(str(binary),cases,flags) for flags in (False,True))
mutations=[
 ("ignore-aliases","catalog.rs","aliases || spelling == found.1","spelling == found.1"),
 ("lose-second-svg-alias","catalog.rs",'"svg" | "Svg" | "SVG" =>','"svg" | "Svg" =>'),
 ("misattribute-tab-label","catalog.rs",'(Self::Tabs, "tabs")','(Self::Tabs, "tab")'),
 ("lose-container-role","catalog/element_tree.rs","super::WidgetKind::Stack | super::WidgetKind::Card","super::WidgetKind::Card"),
 ("map-card-to-leaf","catalog.rs",'(Self::Card, "card")','(Self::Text, "card")'),
 ("lose-alias-buffer-rewrite","catalog/element_tree.rs","if type_name != canonical {","if false && type_name != canonical {"),
 ("different-unknown-error","catalog.rs",'bail!("unsupported display widget {spelling:?}")','bail!("unknown widget {spelling:?}")'),
]
build()
reference=outcome()
for name,rel,before,after in mutations:
    test_file=work/rel
    original=(source/rel).read_text()
    assert original.count(before)==1,(name,before,original.count(before))
    test_file.write_text(original.replace(before,after))
    build()
    try:
        value=outcome()
    except AssertionError:
        print(name,"caught by fixture",flush=True)
    else:
        assert value!=reference,name
        print(name,"caught by transcript",flush=True)
    finally:
        test_file.write_text(original)
