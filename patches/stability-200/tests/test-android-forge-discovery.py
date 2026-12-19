#!/usr/bin/env python3
from pathlib import Path
import difflib, os, shlex, subprocess, tempfile
OLD="#!/usr/bin/env bash\n# Use the same backend as Desktop, also in a standalone Android checkout.\nset -euo pipefail\nroot=$(cd \"$(dirname \"$0\")/..\" && pwd)\npilot=$root/../Proteus-core/.local/forge-pilot/forge\nif [[ -z ${FORGE_HOME:-} && -x $pilot/bin/forge ]]; then\n    FORGE_HOME=$pilot\nfi\nexport FORGE_HOME=${FORGE_HOME:-$HOME/.forge}\nforge=${PROTEUS_FORGE_BINARY:-$FORGE_HOME/bin/forge}\nif [[ ! -x $forge || $(\"$forge\" --forge-version) != 'forge v0.1.4 '* ]]; then\n    echo 'Install Forge v0.1.4 or set FORGE_HOME (see README.md)' >&2\n    exit 1\nfi\ntoolchain=1.100.1\nFORGE_CARGO=${FORGE_CARGO:-$(rustup which --toolchain \"$toolchain\" cargo)}\nFORGE_RUSTC=${FORGE_RUSTC:-$(rustup which --toolchain \"$toolchain\" rustc)}\nexport FORGE_CARGO FORGE_RUSTC\nexport FORGE_JOBS=${FORGE_JOBS:-${CARGO_BUILD_JOBS:-2}} FORGE_THREADS=${FORGE_THREADS:-1}\nexport CARGO_TARGET_DIR=${CARGO_TARGET_DIR:-$root/gpui-lab/build/rust}\nexec \"$forge\" \"$@\"\n"
NEW="#!/usr/bin/env bash\n# Use the same backend as Desktop, also in a standalone Android checkout.\nset -euo pipefail\nroot=$(cd \"$(dirname \"$0\")/..\" && pwd)\npilot=$root/../Proteus-core/.local/forge-pilot/forge\nsupports_forge() {\n    local version\n    [[ -x $1 ]] && version=$(\"$1\" --forge-version) && [[ $version == 'forge v0.1.4 '* ]]\n}\n\nforge=${PROTEUS_FORGE_BINARY:-}\npilot_selected=false\nif [[ -z ${FORGE_HOME:-} && -x $pilot/bin/forge ]]; then\n    if [[ -n $forge ]]; then\n        # Preserve the default resource home of an explicitly selected binary.\n        FORGE_HOME=$pilot\n    elif FORGE_HOME=$pilot supports_forge \"$pilot/bin/forge\"; then\n        FORGE_HOME=$pilot\n        forge=$pilot/bin/forge\n        pilot_selected=true\n    fi\nfi\nexport FORGE_HOME=${FORGE_HOME:-$HOME/.forge}\nforge=${forge:-$FORGE_HOME/bin/forge}\nif [[ $pilot_selected == false ]] && ! supports_forge \"$forge\"; then\n    echo 'Install Forge v0.1.4 or set FORGE_HOME (see README.md)' >&2\n    exit 1\nfi\ntoolchain=1.100.1\nFORGE_CARGO=${FORGE_CARGO:-$(rustup which --toolchain \"$toolchain\" cargo)}\nFORGE_RUSTC=${FORGE_RUSTC:-$(rustup which --toolchain \"$toolchain\" rustc)}\nexport FORGE_CARGO FORGE_RUSTC\nexport FORGE_JOBS=${FORGE_JOBS:-${CARGO_BUILD_JOBS:-2}} FORGE_THREADS=${FORGE_THREADS:-1}\nexport CARGO_TARGET_DIR=${CARGO_TARGET_DIR:-$root/gpui-lab/build/rust}\nexec \"$forge\" \"$@\"\n"

PATCH = "diff --git a/scripts/forge b/scripts/forge\n" + "".join(difflib.unified_diff(
    OLD.splitlines(True), NEW.splitlines(True), fromfile="a/scripts/forge", tofile="b/scripts/forge"))
GOOD="forge v0.1.4 stable"
OLD_CORE="forge v0.1.3 core"
BAD="forge v0.1.6 other"
BROKEN=(GOOD,42)
ARGS=["metadata","--locked","--manifest-path","build path/Cargo.toml","--format-version","1"]
# title, pilot, home, explicit home, binary, expect stock/patch, probes stock/patch
CASES=[
    ("Core 0.1.3 and home 0.1.4",OLD_CORE,GOOD,None,None,None,"home",["pilot"],["pilot","home"]),
    ("Core 0.1.6 and home 0.1.4",BAD,GOOD,None,None,None,"home",["pilot"],["pilot","home"]),
    ("Core version command returns failure",BROKEN,GOOD,None,None,"pilot","home",["pilot"],["pilot","home"]),
    ("Core 0.1.4 preferred over home",GOOD,GOOD,None,None,"pilot","pilot",["pilot"],["pilot"]),
    ("Core 0.1.4 without home",GOOD,None,None,None,"pilot","pilot",["pilot"],["pilot"]),
    ("Pure standalone home",None,GOOD,None,None,"home","home",["home"],["home"]),
    ("Unsupported home without sibling",None,BAD,None,None,None,None,["home"],["home"]),
    ("No candidate",None,None,None,None,None,None,[],[]),
    ("Neither auto candidate supported",OLD_CORE,BAD,None,None,None,None,["pilot"],["pilot","home"]),
    ("Explicit home takes precedence",GOOD,GOOD,GOOD,None,"explicit-home","explicit-home",["explicit-home"],["explicit-home"]),
    ("Explicit bad home must not fall back",GOOD,GOOD,BAD,None,None,None,["explicit-home"],["explicit-home"]),
    ("Explicit missing home must not fall back",GOOD,GOOD,"MISSING",None,None,None,[],[]),
    ("Explicit binary keeps current sibling home",OLD_CORE,GOOD,None,GOOD,"explicit-bin","explicit-bin",["explicit-bin"],["explicit-bin"]),
    ("Explicit bad binary must not fall back",GOOD,GOOD,None,BAD,None,None,["explicit-bin"],["explicit-bin"]),
    ("Explicit version checker printed banner but failed",GOOD,GOOD,None,BROKEN,"explicit-bin",None,["explicit-bin"],["explicit-bin"]),
    ("Explicit missing binary must not fall back",GOOD,GOOD,None,"MISSING",None,None,[],[]),
    ("Explicit home + explicit binary priority unchanged",OLD_CORE,GOOD,GOOD,GOOD,"explicit-bin","explicit-bin",["explicit-bin"],["explicit-bin"]),
    ("Explicit binary without sibling keeps user home",None,BAD,None,GOOD,"explicit-bin","explicit-bin",["explicit-bin"],["explicit-bin"]),
]

def install(path,name,banner):
    if banner in (None,"MISSING"): return
    text,status = banner if isinstance(banner,tuple) else (banner,0)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        '#!/bin/bash\nset -eu\n'
        'if [[ "$1" == --forge-version ]]; then\n'
        f'  printf "%s\\t%s\\n" {shlex.quote(name)} "$FORGE_HOME" >> "$TEST_PROBES"\n'
        f'  printf "%s\\n" {shlex.quote(text)}\n'
        f'  exit {status}\nfi\n'
        f'printf "%s\\0" {shlex.quote(name)} "$FORGE_HOME" "$FORGE_CARGO" "$FORGE_RUSTC" "$FORGE_JOBS" "$FORGE_THREADS" "$CARGO_TARGET_DIR" "$@"\n'
    )
    path.chmod(0o755)

def run_case(path, case, patched, overrides):
    title,pbanner,hbanner,ebanner,bbanner,result_stock,result_patch,probes_stock,probes_patch = case
    repo=path/"Android tree"
    script=repo/"scripts/forge"
    script.parent.mkdir(parents=True)
    script.write_text(NEW if patched else OLD)
    script.chmod(0o755)
    pilot=path/"Proteus-core/.local/forge-pilot/forge"
    home=path/"User home/.forge"
    explicit_home=path/"Explicit home"
    explicit_bin=path/"Tools with spaces/forge explicit"
    probes=path/"probes"
    install(pilot/"bin/forge","pilot",pbanner)
    install(home/"bin/forge","home",hbanner)
    install(explicit_home/"bin/forge","explicit-home",ebanner)
    install(explicit_bin,"explicit-bin",bbanner)
    # Verify normal Rust version selection and explicit compiler parameters without rustup install.
    binpath=path/"test bin"
    binpath.mkdir()
    fake=binpath/"rustup"
    fake.write_text('#!/bin/bash\nset -eu\n[[ "$*" == "which --toolchain 1.100.1 cargo" || "$*" == "which --toolchain 1.100.1 rustc" ]]\nprintf "rustup/%s\\n" "$4"\n')
    fake.chmod(0o755)
    env={"HOME":str(home.parent),"PATH":str(binpath)+":"+os.defpath,"TEST_PROBES":str(probes)}
    if ebanner is not None: env["FORGE_HOME"]=str(explicit_home)
    if bbanner is not None: env["PROTEUS_FORGE_BINARY"]=str(explicit_bin)
    if overrides: env.update(FORGE_CARGO="/explicit cargo", FORGE_RUSTC="/explicit rustc", CARGO_BUILD_JOBS="8", FORGE_THREADS="3", CARGO_TARGET_DIR="/external target dir")
    else: env["CARGO_BUILD_JOBS"]="5"
    run=subprocess.run([str(script),*ARGS],env=env,cwd=path,capture_output=True)
    expected=result_patch if patched else result_stock
    observations=[line.split("\t",1) for line in probes.read_text().splitlines()] if probes.exists() else []
    observed_probes=[name for name,resource_home in observations]
    assert observed_probes==(probes_patch if patched else probes_stock),(title,patched,observations,run)
    for name,resource_home in observations:
        want_probe_home=(
            pilot if name=="pilot" else
            home if name=="home" else
            explicit_home if ebanner is not None else
            pilot if pbanner is not None else
            home
        )
        assert resource_home and Path(resource_home).resolve()==want_probe_home, (title,patched,name,resource_home,want_probe_home)
    if expected is None:
        assert run.returncode==1 and b"Install Forge v0.1.4" in run.stderr and not run.stdout,(title,patched,run)
    else:
        chosen_home=explicit_home if ebanner is not None else pilot if expected=="pilot" or (expected=="explicit-bin" and pbanner is not None) else home
        env_part=["/explicit cargo","/explicit rustc","8","3","/external target dir"] if overrides else ["rustup/cargo","rustup/rustc","5","1",str(repo/"gpui-lab/build/rust")]
        fields=run.stdout.decode().split("\0")
        assert len(fields)>1, (title,patched,run)
        actual_execution_home=fields[1]
        assert [(resource_home) for name,resource_home in observations if name==expected]==[actual_execution_home],(title,patched,observations,actual_execution_home)
        fields[1]=str(Path(actual_execution_home).resolve())
        assert run.returncode==0 and fields==[expected,str(chosen_home),*env_part,*ARGS,""], (title,patched,run,fields)
    print(f"{title}; {'patch' if patched else 'stock'}; {'explicit' if overrides else 'default'} Rust => {expected or 'refused'}")

output=Path(__file__).with_name("android-forge-fallback.patch")
output.write_text(PATCH)
with tempfile.TemporaryDirectory(prefix="android-forge-fallback-cases-") as d:
    base=Path(d)
    n=0
    for c in CASES:
        for patched in (False,True):
            for overrides in (False,True):
                run_case(base/str(n),c,patched,overrides)
                n+=1
    replay=base/"strict-replay"
    dst=replay/"scripts/forge"
    dst.parent.mkdir(parents=True)
    dst.write_text(OLD)
    for opts in ([],["--reverse"]):
        subprocess.run(["git","apply","--whitespace=error",*opts,str(output)],cwd=replay,check=True)
        assert dst.read_text()==(OLD if opts else NEW)
print(f"ANDROID_FORGE_DISCOVERY_CASES={n}; strict apply and reverse exact")

