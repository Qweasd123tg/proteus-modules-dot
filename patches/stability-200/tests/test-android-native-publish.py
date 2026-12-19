#!/usr/bin/env python3
from pathlib import Path
import sys
import os, resource, shutil, stat, subprocess, tempfile

STOCK = "#!/usr/bin/env bash\nset -euo pipefail\ncd \"$(dirname \"$0\")\"\n: \"${ANDROID_HOME:?Set ANDROID_HOME to the Android SDK}\"\nndk=${ANDROID_NDK_HOME:-$ANDROID_HOME/ndk/23.2.8568313}\ncase ${1:-} in\n    arm64-v8a) target=aarch64-linux-android;;\n    x86_64) target=x86_64-linux-android;;\n    *) echo \"Expected arm64-v8a or x86_64\" >&2; exit 2;;\nesac\nbin=$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin\nclang=$bin/${target}29-clang\nkey=${target//-/_}\nexport RUST_FONTCONFIG_DLOPEN=on CARGO_INCREMENTAL=0\nexport CARGO_TARGET_DIR=${CARGO_TARGET_DIR:-$PWD/build/rust}\n# Forge uses the NDK assembler for inline assembly. NDK 23 cannot\n# assemble portable-atomic's optional LSE128/RCpc3 runtime dispatch paths.\n# Retain its baseline ARMv8 atomics on old assemblers only.\nflags='-C link-arg=-Wl,-z,max-page-size=16384'\nif [[ $target == aarch64-linux-android ]] && ! printf '.arch_extension lse128\\n.arch_extension rcpc3\\n' | \\\n    \"$clang\" -x assembler -c -o /dev/null - 2>/dev/null; then\n    flags+=' --cfg portable_atomic_no_outline_atomics'\nfi\npython3 compat.py \"$target\"\nenv \"CC_$key=$clang\" \"AR_$key=$bin/llvm-ar\" \"CXX_$key=$clang++\" \\\n    \"CARGO_TARGET_${key^^}_LINKER=$clang\" \\\n    \"CARGO_TARGET_${key^^}_RUSTFLAGS=$flags\" \\\n    ../scripts/forge build --manifest-path \"build/$target/Cargo.toml\" --locked --release --target \"$target\"\nmkdir -p \"build/native/$1\"\ncp \"$CARGO_TARGET_DIR/$target/release/libproteus_lab.so\" \"build/native/$1/\"\n"
NEW = "#!/usr/bin/env bash\nset -euo pipefail\ncd \"$(dirname \"$0\")\"\n: \"${ANDROID_HOME:?Set ANDROID_HOME to the Android SDK}\"\nndk=${ANDROID_NDK_HOME:-$ANDROID_HOME/ndk/23.2.8568313}\ncase ${1:-} in\n    arm64-v8a) target=aarch64-linux-android;;\n    x86_64) target=x86_64-linux-android;;\n    *) echo \"Expected arm64-v8a or x86_64\" >&2; exit 2;;\nesac\nbin=$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin\nclang=$bin/${target}29-clang\nkey=${target//-/_}\nexport RUST_FONTCONFIG_DLOPEN=on CARGO_INCREMENTAL=0\nexport CARGO_TARGET_DIR=${CARGO_TARGET_DIR:-$PWD/build/rust}\n# Forge uses the NDK assembler for inline assembly. NDK 23 cannot\n# assemble portable-atomic's optional LSE128/RCpc3 runtime dispatch paths.\n# Retain its baseline ARMv8 atomics on old assemblers only.\nflags='-C link-arg=-Wl,-z,max-page-size=16384'\nif [[ $target == aarch64-linux-android ]] && ! printf '.arch_extension lse128\\n.arch_extension rcpc3\\n' | \\\n    \"$clang\" -x assembler -c -o /dev/null - 2>/dev/null; then\n    flags+=' --cfg portable_atomic_no_outline_atomics'\nfi\npython3 compat.py \"$target\"\nenv \"CC_$key=$clang\" \"AR_$key=$bin/llvm-ar\" \"CXX_$key=$clang++\" \\\n    \"CARGO_TARGET_${key^^}_LINKER=$clang\" \\\n    \"CARGO_TARGET_${key^^}_RUSTFLAGS=$flags\" \\\n    ../scripts/forge build --manifest-path \"build/$target/Cargo.toml\" --locked --release --target \"$target\"\nnative=\"build/native/$1\"\nmkdir -p -- \"$native\"\n# Keep the previous complete library if the copy runs out of disk space.\nstaging=$(mktemp -d -- \"$native/.native.XXXXXX\")\ntrap 'rm -rf -- \"$staging\"' EXIT\ncp -- \"$CARGO_TARGET_DIR/$target/release/libproteus_lab.so\" \"$staging/libproteus_lab.so\"\nmv -fT -- \"$staging/libproteus_lab.so\" \"$native/libproteus_lab.so\"\n"
PATCH = "diff --git a/gpui-lab/native.sh b/gpui-lab/native.sh\n--- a/gpui-lab/native.sh\n+++ b/gpui-lab/native.sh\n@@ -25,6 +25,11 @@ python3 compat.py \"$target\"\n env \"CC_$key=$clang\" \"AR_$key=$bin/llvm-ar\" \"CXX_$key=$clang++\" \\\n     \"CARGO_TARGET_${key^^}_LINKER=$clang\" \\\n     \"CARGO_TARGET_${key^^}_RUSTFLAGS=$flags\" \\\n     ../scripts/forge build --manifest-path \"build/$target/Cargo.toml\" --locked --release --target \"$target\"\n-mkdir -p \"build/native/$1\"\n-cp \"$CARGO_TARGET_DIR/$target/release/libproteus_lab.so\" \"build/native/$1/\"\n+native=\"build/native/$1\"\n+mkdir -p -- \"$native\"\n+# Keep the previous complete library if the copy runs out of disk space.\n+staging=$(mktemp -d -- \"$native/.native.XXXXXX\")\n+trap 'rm -rf -- \"$staging\"' EXIT\n+cp -- \"$CARGO_TARGET_DIR/$target/release/libproteus_lab.so\" \"$staging/libproteus_lab.so\"\n+mv -fT -- \"$staging/libproteus_lab.so\" \"$native/libproteus_lab.so\"\n"
STACK42 = "diff --git a/gpui-lab/native.sh b/gpui-lab/native.sh\n--- a/gpui-lab/native.sh\n+++ b/gpui-lab/native.sh\n@@ -8,6 +8,8 @@\n     x86_64) target=x86_64-linux-android;;\n     *) echo \"Expected arm64-v8a or x86_64\" >&2; exit 2;;\n esac\n+# Verify the Desktop wire/schema and theme pin before compiling a local APK.\n+python3 ../scripts/sync_desktop.py\n bin=$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin\n clang=$bin/${target}29-clang\n key=${target//-/_}\n"
PIN = Path(sys.argv[1]).resolve()
ABIS = {"arm64-v8a":"aarch64-linux-android", "x86_64":"x86_64-linux-android"}
LIB = "libproteus_lab.so"
NEW_BYTES = b"FORGE-RESULT:" + bytes(range(256))*31
OLD_BYTES = b"PREVIOUS-RESOLVED-RELEASE:" + bytes(range(63,-1,-1))*81
other_bytes = b"OTHER ABI, must never change"
count=0

def run(cmd,cwd=None,**kwargs):
    return subprocess.run(cmd,cwd=cwd,text=True,capture_output=True,**kwargs)

def check_run(cmd,cwd=None,**kwargs):
    r=run(cmd,cwd,**kwargs)
    assert r.returncode==0,r
    return r

def setup(root,patched,gate42,abi):
    gp=root/"gpui-lab"
    gp.mkdir(parents=True)
    native=gp/"native.sh"
    native.write_text(STOCK)
    native.chmod(0o755)
    if gate42:
        check_run(["git","apply","--whitespace=error","-"],root,input=STACK42)
    if patched:
        check_run(["git","apply","--whitespace=error","-"],root,input=PATCH)
    # The authoritative gate is the exact current Python script and 13 real pinned contents.
    scripts=root/"scripts"
    scripts.mkdir()
    shutil.copy2(PIN/"scripts/sync_desktop.py",scripts)
    shutil.copytree(PIN/"branding",root/"branding")
    forge=scripts/"forge"
    forge.write_text("#!/bin/bash\nset -eu\nprintf 'FORGE:%s\\n' \"${@: -1}\"\nexit \"${TEST_FORGE_FAIL:-0}\"\n")
    forge.chmod(0o755)
    (gp/"compat.py").write_text("import sys\nprint('COMPAT:' + sys.argv[1])\n")
    sdk=root/"sdk with spaces"
    for target in ABIS.values():
        clang=sdk/"ndk"/"23.2.8568313"/"toolchains/llvm/prebuilt/linux-x86_64/bin"/(target+"29-clang")
        clang.parent.mkdir(parents=True,exist_ok=True)
        clang.write_text("#!/bin/bash\ncat >/dev/null\n")
        clang.chmod(0o755)
    cargo=root/"external target path"
    source=cargo/ABIS[abi]/"release"/LIB
    source.parent.mkdir(parents=True)
    source.write_bytes(NEW_BYTES)
    source.chmod(0o751)
    final=gp/"build/native"/abi/LIB
    final.parent.mkdir(parents=True)
    other=gp/"build/native"/next(a for a in ABIS if a!=abi)/LIB
    other.parent.mkdir(parents=True)
    other.write_bytes(other_bytes)
    env=os.environ.copy()
    env.pop('ANDROID_NDK_HOME',None)
    env.update(ANDROID_HOME=str(sdk),CARGO_TARGET_DIR=str(cargo))
    return native,source,final,other,env

def rlimit():
    # Do not fill the disk or simulate cp. Real GNU cp partially writes then receives SIGXFSZ.
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4096,4096))

def scenario(root,patched,gate42,abi,case):
    global count
    native,source,final,other,env=setup(root,patched,gate42,abi)
    if case in ("no_previous","new_success"):
        pass
    elif case=="rename_error":
        final.mkdir()
    else:
        final.write_bytes(OLD_BYTES)
        final.chmod(0o751)
    if case=="forge_failure": env["TEST_FORGE_FAIL"]="47"
    if case=="missing_source": source.unlink()
    if case=="branding_drift": (root/"branding/wire.rs").write_bytes(b"mismatched")
    if case=="publish":
        # An already opened reader still sees its full previous version after atomic generation swap.
        with final.open("rb", buffering=0) as previous:
            r=run([str(native),abi],root,env=env)
            assert r.returncode==0 and final.read_bytes()==NEW_BYTES,r
            assert previous.read()==(OLD_BYTES if patched else NEW_BYTES),(patched,gate42,abi)
    else:
        r=run([str(native),abi],root,env=env,preexec_fn=rlimit if case in ("partial","no_previous") else None)
        if case in ("partial","no_previous"):
            assert r.returncode!=0 and "FORGE:"+ABIS[abi] in r.stdout,r
            assert "File size limit exceeded" in r.stderr, r
            if patched:
                if case=="partial": assert final.read_bytes()==OLD_BYTES
                else: assert not final.exists()
            else:
                assert final.read_bytes()==NEW_BYTES[:4096]
        elif case=="forge_failure":
            assert r.returncode==47 and final.read_bytes()==OLD_BYTES,r
        elif case=="missing_source":
            assert r.returncode!=0 and final.read_bytes()==OLD_BYTES,r
        elif case=="branding_drift":
            assert gate42 and r.returncode!=0 and "Desktop snapshot differs" in r.stderr and "FORGE" not in r.stdout and final.read_bytes()==OLD_BYTES,r
        elif case=="rename_error":
            assert patched and r.returncode!=0 and final.is_dir() and not list(final.iterdir()),r
        elif case=="new_success":
            assert r.returncode==0 and final.read_bytes()==NEW_BYTES,r
    assert not list(final.parent.glob(".native.*")),(patched,gate42,abi,case)
    assert other.read_bytes()==other_bytes
    if case in ("publish","new_success"):
        # cp inherits executable mode from Forge output for normal umask; old file was also executable.
        assert stat.S_IMODE(final.stat().st_mode)==0o751
    print(f"{'patched' if patched else 'stock'} / #42={gate42} / {abi} / {case}: OK")
    count+=1

with tempfile.TemporaryDirectory(prefix="android-native-stage-cases-") as d:
    temp=Path(d)
    for gate42 in (False,True):
        for patched in (False,True):
            for abi in ABIS:
                for case in ("partial","no_previous","publish","new_success","forge_failure","missing_source") + (("branding_drift",) if gate42 else ()) + (("rename_error",) if patched else ()):
                    scenario(temp/str(count),patched,gate42,abi,case)
    # Verify reverse strictly and before/after are literal expected source, with and without #42.
    for gate42 in (False,True):
        parent=temp/("reverse-gate"+str(gate42))
        setup(parent,False,gate42,"arm64-v8a")
        file=parent/"gpui-lab/native.sh"
        before=file.read_text()
        check_run(["git","apply","--whitespace=error","-"],parent,input=PATCH)
        post=file.read_text()
        assert post==NEW if not gate42 else post.replace("# Verify the Desktop wire/schema and theme pin before compiling a local APK.\npython3 ../scripts/sync_desktop.py\n","")==NEW
        check_run(["git","apply","--whitespace=error","--reverse","-"],parent,input=PATCH)
        assert file.read_text()==before
print(f"ANDROID_NATIVE_PUBLICATION_BASH_CASES={count} plus strict apply/reverse on both bases")

