#!/usr/bin/env python3
import difflib, hashlib, os, shutil, subprocess, tempfile
from pathlib import Path
OLD="#!/usr/bin/env bash\n# Linux + Android SDK. The UI and remote client are rendered by GPUI.\nset -euo pipefail\ncd \"$(dirname \"$0\")\"\n: \"${ANDROID_HOME:?Set ANDROID_HOME}\"\nabi=${1:-arm64-v8a}\n./native.sh \"$abi\"\ntools=$ANDROID_HOME/build-tools/36.1.0\nandroid=$ANDROID_HOME/platforms/android-36/android.jar\nout=$PWD/build\nwork=$(mktemp -d \"$out/apk.XXXXXX\")\ntrap 'rm -rf -- \"$work\"' EXIT\n# Use the IME and clipboard bridges from the exact Cargo.lock checkout.\ngp=$(python3 notices.py \"$abi\" \"$work/NOTICES.txt\")\nmkdir -p \"$work/classes\" \"$work/dex\"\n# Pin the QR decoder independently of any local build tool caches.\nsha=71de5d89341b5fcf5dd89da7f44e84d825d0e084cdf3ec77c9abe26b0f0ceb13\njar=${ZXING_JAR:-$out/core-3.5.4.jar}\nif [[ ! -f $jar ]]; then\n    [[ -z ${ZXING_JAR:-} ]] || { echo \"Missing ZXING_JAR: $jar\" >&2; exit 1; }\n    curl --fail --silent --show-error https://repo.maven.apache.org/maven2/com/google/zxing/core/3.5.4/core-3.5.4.jar -o \"$work/zxing.jar\"\n    echo \"$sha  $work/zxing.jar\" | sha256sum --check --status\n    mv \"$work/zxing.jar\" \"$jar\"\nfi\necho \"$sha  $jar\" | sha256sum --check --status\n# Keep the locked IME bridge, but use gpui-mobile's process-lived host. A\n# NativeActivity would spawn a second GPUI app on a different native thread.\npython3 - \"$gp/src/android/java/dev/gpui/mobile/GpuiInputActivity.java\" \"$work/GpuiInputActivity.java\" <<'PYTHON'\nfrom pathlib import Path\nimport sys\nsrc = Path(sys.argv[1]).read_text()\nif src.count('extends NativeActivity') != 1:\n    raise SystemExit('Check gpui-mobile Activity superclass before updating')\nPath(sys.argv[2]).write_text('// Proteus: attach the IME to a host-owned surface.\\n' +\n    src.replace('extends NativeActivity', 'extends android.app.Activity'))\nPYTHON\njavac -encoding UTF-8 --release 11 -classpath \"$android:$jar\" -d \"$work/classes\" \\\n    \"$work/GpuiInputActivity.java\" \\\n    \"$gp/src/android/java/dev/gpui/mobile/GpuiPlatformView.java\" \\\n    \"$gp/src/packages/clipboard/java/dev/gpui/mobile/GpuiClipboard.java\" LabActivity.java Platform.java\n\"$tools/d8\" --lib \"$android\" --min-api 29 --release --output \"$work/dex\" \"$jar\" \"$work\"/classes/dev/gpui/mobile/*.class \"$work\"/classes/dev/proteus/gpuilab/*.class\n\"$tools/aapt2\" compile --dir res -o \"$work/res.zip\"\n\"$tools/aapt2\" link -I \"$android\" --manifest AndroidManifest.xml -o \"$work/base.apk\" \"$work/res.zip\"\npython3 - \"$work\" \"$abi\" <<'PY'\nfrom pathlib import Path\nimport sys,zipfile\nwork, abi = sys.argv[1:]\np = Path(work)\nwith zipfile.ZipFile(p/'base.apk','a',zipfile.ZIP_DEFLATED) as z:\n    z.write(p/'dex/classes.dex','classes.dex')\n    z.write(f'build/native/{abi}/libproteus_lab.so',f'lib/{abi}/libproteus_lab.so')\n    z.write(p/'NOTICES.txt','assets/licenses/NOTICES.txt')\nPY\n\"$tools/zipalign\" -f -P 16 4 \"$work/base.apk\" \"$work/aligned.apk\"\n# CI may supply the Lab signing key. Never silently replace a missing release key.\napk=$out/Proteus-GPUI-Lab-$abi.apk\nif [[ -n ${PROTEUS_LAB_KEYSTORE:-} ]]; then\n    \"$tools/apksigner\" sign --ks \"$PROTEUS_LAB_KEYSTORE\" --ks-key-alias \"${KEY_ALIAS:?}\" \\\n        --ks-pass env:STORE_PASSWORD --key-pass env:KEY_PASSWORD --out \"$apk\" \"$work/aligned.apk\"\nelse\n    key=$out/lab-debug.keystore\n    if [[ ! -e $key ]]; then\n        keytool -genkeypair -alias lab -keystore \"$key\" -storepass android -keypass android \\\n            -keyalg RSA -keysize 2048 -validity 3650 -dname 'CN=Proteus Lab Debug'\n    fi\n    \"$tools/apksigner\" sign --ks \"$key\" --ks-pass pass:android --out \"$apk\" \"$work/aligned.apk\"\nfi\n\"$tools/apksigner\" verify \"$apk\"\n\"$tools/zipalign\" -c -P 16 4 \"$apk\"\nsha256sum \"$apk\"\n"
NEW="#!/usr/bin/env bash\n# Linux + Android SDK. The UI and remote client are rendered by GPUI.\nset -euo pipefail\ncd \"$(dirname \"$0\")\"\n: \"${ANDROID_HOME:?Set ANDROID_HOME}\"\nabi=${1:-arm64-v8a}\n./native.sh \"$abi\"\ntools=$ANDROID_HOME/build-tools/36.1.0\nandroid=$ANDROID_HOME/platforms/android-36/android.jar\nout=$PWD/build\nwork=$(mktemp -d \"$out/apk.XXXXXX\")\ntrap 'rm -rf -- \"$work\"' EXIT\n# Use the IME and clipboard bridges from the exact Cargo.lock checkout.\ngp=$(python3 notices.py \"$abi\" \"$work/NOTICES.txt\")\nmkdir -p \"$work/classes\" \"$work/dex\"\n# Pin the QR decoder independently of any local build tool caches.\nsha=71de5d89341b5fcf5dd89da7f44e84d825d0e084cdf3ec77c9abe26b0f0ceb13\njar=${ZXING_JAR:-$out/core-3.5.4.jar}\nvalid_zxing() {\n    [[ -f $1 ]] && printf '%s  %s\\n' \"$sha\" \"$1\" | sha256sum --check --status\n}\nif ! valid_zxing \"$jar\"; then\n    if [[ -n ${ZXING_JAR:-} ]]; then\n        echo \"ZXING_JAR is missing or has the wrong checksum: $jar\" >&2\n        exit 1\n    fi\n    # Repair only the managed cache, and only after verifying the complete download.\n    curl --fail --silent --show-error https://repo.maven.apache.org/maven2/com/google/zxing/core/3.5.4/core-3.5.4.jar -o \"$work/zxing.jar\"\n    valid_zxing \"$work/zxing.jar\" || { echo \"Downloaded ZXing jar has the wrong checksum\" >&2; exit 1; }\n    mv -fT -- \"$work/zxing.jar\" \"$jar\"\nfi\n# Keep the locked IME bridge, but use gpui-mobile's process-lived host. A\n# NativeActivity would spawn a second GPUI app on a different native thread.\npython3 - \"$gp/src/android/java/dev/gpui/mobile/GpuiInputActivity.java\" \"$work/GpuiInputActivity.java\" <<'PYTHON'\nfrom pathlib import Path\nimport sys\nsrc = Path(sys.argv[1]).read_text()\nif src.count('extends NativeActivity') != 1:\n    raise SystemExit('Check gpui-mobile Activity superclass before updating')\nPath(sys.argv[2]).write_text('// Proteus: attach the IME to a host-owned surface.\\n' +\n    src.replace('extends NativeActivity', 'extends android.app.Activity'))\nPYTHON\njavac -encoding UTF-8 --release 11 -classpath \"$android:$jar\" -d \"$work/classes\" \\\n    \"$work/GpuiInputActivity.java\" \\\n    \"$gp/src/android/java/dev/gpui/mobile/GpuiPlatformView.java\" \\\n    \"$gp/src/packages/clipboard/java/dev/gpui/mobile/GpuiClipboard.java\" LabActivity.java Platform.java\n\"$tools/d8\" --lib \"$android\" --min-api 29 --release --output \"$work/dex\" \"$jar\" \"$work\"/classes/dev/gpui/mobile/*.class \"$work\"/classes/dev/proteus/gpuilab/*.class\n\"$tools/aapt2\" compile --dir res -o \"$work/res.zip\"\n\"$tools/aapt2\" link -I \"$android\" --manifest AndroidManifest.xml -o \"$work/base.apk\" \"$work/res.zip\"\npython3 - \"$work\" \"$abi\" <<'PY'\nfrom pathlib import Path\nimport sys,zipfile\nwork, abi = sys.argv[1:]\np = Path(work)\nwith zipfile.ZipFile(p/'base.apk','a',zipfile.ZIP_DEFLATED) as z:\n    z.write(p/'dex/classes.dex','classes.dex')\n    z.write(f'build/native/{abi}/libproteus_lab.so',f'lib/{abi}/libproteus_lab.so')\n    z.write(p/'NOTICES.txt','assets/licenses/NOTICES.txt')\nPY\n\"$tools/zipalign\" -f -P 16 4 \"$work/base.apk\" \"$work/aligned.apk\"\n# CI may supply the Lab signing key. Never silently replace a missing release key.\napk=$out/Proteus-GPUI-Lab-$abi.apk\nif [[ -n ${PROTEUS_LAB_KEYSTORE:-} ]]; then\n    \"$tools/apksigner\" sign --ks \"$PROTEUS_LAB_KEYSTORE\" --ks-key-alias \"${KEY_ALIAS:?}\" \\\n        --ks-pass env:STORE_PASSWORD --key-pass env:KEY_PASSWORD --out \"$apk\" \"$work/aligned.apk\"\nelse\n    key=$out/lab-debug.keystore\n    if [[ ! -e $key ]]; then\n        keytool -genkeypair -alias lab -keystore \"$key\" -storepass android -keypass android \\\n            -keyalg RSA -keysize 2048 -validity 3650 -dname 'CN=Proteus Lab Debug'\n    fi\n    \"$tools/apksigner\" sign --ks \"$key\" --ks-pass pass:android --out \"$apk\" \"$work/aligned.apk\"\nfi\n\"$tools/apksigner\" verify \"$apk\"\n\"$tools/zipalign\" -c -P 16 4 \"$apk\"\nsha256sum \"$apk\"\n"

BUNDLE=Path(__file__).resolve().parent
JAR=BUNDLE/"upstream-zxing.jar"
DIGEST="71de5d89341b5fcf5dd89da7f44e84d825d0e084cdf3ec77c9abe26b0f0ceb13"
assert OLD.count("sha="+DIGEST)==NEW.count("sha="+DIGEST)==1
assert hashlib.sha256(JAR.read_bytes()).hexdigest()==DIGEST
FIVE=Path("/tmp/proteus-200-w2.laMdaA/0005-android-preserve-previous-apk.patch")
FIFTY=Path("/tmp/proteus-200-w12.R83l63/0050-android-publish-debug-store-without-replacing-signer.patch")
PATCH=BUNDLE/"android-repair-managed-zxing-cache.patch"
PATCH.write_text("diff --git a/gpui-lab/apk.sh b/gpui-lab/apk.sh\n"+"".join(difflib.unified_diff(
    OLD.splitlines(True),NEW.splitlines(True),fromfile="a/gpui-lab/apk.sh",tofile="b/gpui-lab/apk.sh")))
TRUNCATED=JAR.read_bytes()[:8192]

def checked(args,cwd):
    p=subprocess.run(args,cwd=cwd,text=True,capture_output=True,timeout=12)
    assert p.returncode==0,(args,p)

def put(path,data, executable=False):
    path.parent.mkdir(exist_ok=True,parents=True)
    if isinstance(data,str): path.write_text(data)
    else: path.write_bytes(data)
    if executable: path.chmod(0o755)

CURL=r"""#!/usr/bin/env bash
set -eu
[[ "$#" == 6 && "$1" == --fail && "$2" == --silent && "$3" == --show-error &&
   "$4" == 'https://repo.maven.apache.org/maven2/com/google/zxing/core/3.5.4/core-3.5.4.jar' && "$5" == -o ]]
case "$6" in "$LAB/build/apk."*/zxing.jar) ;; *) exit 96;; esac
test ! -e "$6"
printf 'download\n' >> "$CALLS"
case "$TRANSPORT" in
    good) cp -- "$UPSTREAM_ZXING" "$6";;
    bad) head -c 5035 "$UPSTREAM_ZXING" > "$6";;
    unavailable) head -c 100 "$UPSTREAM_ZXING" > "$6"; exit 22;;
    *) exit 98;;
esac
"""
JAVAC=r"""#!/usr/bin/env python3
from pathlib import Path
import os,sys
assert Path(sys.argv[sys.argv.index("-classpath")+1].split(":",1)[1]).read_bytes()==Path(os.environ["UPSTREAM_ZXING"]).read_bytes()
with Path(os.environ["CALLS"]).open("a") as f:
    print("valid jar reached javac",file=f)
raise SystemExit(79)
"""

def setup(root,patched,stack):
    lab=root/"gpui-lab"
    script=lab/"apk.sh"
    put(script,OLD,True)
    if stack:
        for p in (FIVE,FIFTY):
            checked(["git","apply","--whitespace=error",str(p)],root)
    if patched:
        checked(["git","apply","--whitespace=error",str(PATCH)],root)
    put(lab/"native.sh","#!/bin/bash\nset -eu\nmkdir -p build\n",True)
    put(lab/"notices.py","from pathlib import Path\nimport sys\nPath(sys.argv[2]).write_text('fixture')\nprint((Path.cwd()/'upstream').resolve())\n")
    put(lab/"upstream/src/android/java/dev/gpui/mobile/GpuiInputActivity.java","public class GpuiInputActivity extends NativeActivity {}\n")
    sdk=root/"SDK path"
    sdk.mkdir()
    bin_=root/"commands"
    put(bin_/"curl",CURL,True)
    put(bin_/"javac",JAVAC,True)
    env=os.environ.copy()
    env.pop("ZXING_JAR",None)
    env.update(ANDROID_HOME=str(sdk), LAB=str(lab), CALLS=str(root/"calls"),
               PATH=str(bin_)+":"+os.environ["PATH"],UPSTREAM_ZXING=str(JAR))
    return lab,script,env

# name, managed setup, explicit setup, transport, stock reached compiler/download, patched reached compiler/download
CASES=[
    ("truncated managed", "bad", None, "good", (False,0), (True,1)),
    ("missing managed", None, None, "good", (True,1), (True,1)),
    ("correct managed", "good", None, "unavailable", (True,0), (True,0)),
    ("bad replacement", "bad", None, "bad", (False,0), (False,1)),
    ("bad download with empty cache", None, None, "bad", (False,1), (False,1)),
    ("offline replacement", "bad", None, "unavailable", (False,0), (False,1)),
    ("offline empty cache", None, None, "unavailable", (False,1), (False,1)),
    ("missing explicit; managed good", "good", "missing", "good", (False,0), (False,0)),
    ("wrong explicit; managed good", "good", "bad", "good", (False,0), (False,0)),
    ("good explicit; managed invalid", "bad", "good", "unavailable", (True,0), (True,0)),
    ("default path is a directory", "dir", None, "good", (False,1), (False,1)),
]

def scenario(root,case,patched,stack,abi):
    title,managed,explicit,transport,stock,wanted=case
    lab,script,env=setup(root,patched,stack)
    cache=lab/"build/core-3.5.4.jar"
    custom=root/"caller cache/custom.jar"
    before=None
    if managed=="good":
        shutil.copyfile(JAR,cache) if cache.parent.exists() else put(cache,JAR.read_bytes())
    elif managed=="bad":
        put(cache,TRUNCATED)
    elif managed=="dir":
        put(cache/"preserve-marker","previous")
    identity=cache.stat().st_ino if cache.is_file() else None
    if explicit=="good":
        put(custom,JAR.read_bytes())
    elif explicit=="bad":
        put(custom,TRUNCATED)
    if explicit:
        env["ZXING_JAR"]=str(custom)
    env["TRANSPORT"]=transport
    p=subprocess.run([str(script),abi],cwd=root,env=env,text=True,capture_output=True,timeout=8)
    log=root/"calls"
    calls=log.read_text().splitlines() if log.exists() else []
    compiler, downloads=wanted if patched else stock
    assert (p.returncode==79)==compiler and p.returncode!=0 and calls.count("download")==downloads,(title,abi,patched,stack,p,calls)
    assert ("valid jar reached javac" in calls)==compiler
    if managed=="dir":
        # On unpatched mv (without -T) the artifact slips inside the directory and the later
        # check rightly fails; the variant only protects the original complete cache name.
        assert (cache/"preserve-marker").read_text()=="previous"
        if patched: assert sorted(i.name for i in cache.iterdir())==["preserve-marker"]
    elif explicit or not downloads or not compiler:
        if managed:
            assert cache.read_bytes()==(JAR.read_bytes() if managed=="good" else TRUNCATED)
            assert cache.stat().st_ino==identity
        else:
            assert not cache.exists()
    else:
        assert cache.read_bytes()==JAR.read_bytes() and cache.stat().st_ino!=identity
    if explicit=="good":
        assert custom.read_bytes()==JAR.read_bytes()
    if explicit=="bad":
        assert custom.read_bytes()==TRUNCATED
    if explicit=="missing":
        assert not custom.exists()
    assert not list(cache.parent.glob("apk.*"))
    if title=="bad replacement" and patched: assert "wrong checksum" in p.stderr
    if title=="wrong explicit; managed good" and patched: assert "ZXING_JAR" in p.stderr

count=0
with tempfile.TemporaryDirectory(prefix="android-zxing-cache-cases-") as t:
    base=Path(t)
    for case in CASES:
        for stack in (False,True):
            for patched in (False,True):
                for abi in ("arm64-v8a","x86_64"):
                    scenario(base/str(count),case,patched,stack,abi)
                    count+=1
        print(case[0]+" verified both ABIs, stock/patched, base/prior stack",flush=True)
    for stack in (False,True):
        root=base/f"reverse-{stack}"
        _,script,_=setup(root,False,stack)
        before=script.read_bytes()
        for flags in ([],["--reverse"]):
            checked(["git","apply","--whitespace=error",*flags,str(PATCH)],root)
        assert script.read_bytes()==before
print(f"ANDROID_APK_ZXING_CACHE_CASES={count}; authentic 3.5.4 archive, actual SHA gate, strict apply/reverse")

