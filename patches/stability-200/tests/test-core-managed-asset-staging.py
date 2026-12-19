import os
from pathlib import Path
import runpy
import shutil
import stat
import sys
import tempfile
import unittest

base, fixed = map(lambda x: Path(x).resolve(), sys.argv[1:3])
suite_src = base/"scripts/test_install_staging.py"
ns=runpy.run_path(str(suite_src))
Harness=ns["InstallStagingTests"]
executable=ns["executable"]
rel=Path("fragments/codex-runtime.toml")
source_content=(base/"configs"/rel).read_bytes()
original=b"# existing complete fragment before upgrade\n"
partial=b"# partial write"

def check(script, patched, kind):
    test=Harness()
    test.setUp()
    try:
        config=test.root/"config/configs"
        destination=config/rel
        destination.parent.mkdir(parents=True)
        named=config/"config.toml"
        named.write_bytes(b"# user-owned untouched named profile\n")
        actual=destination
        if kind=="directory":
            destination.mkdir()
        else:
            if kind=="symlink":
                actual=test.root/"linked-file.toml"
                destination.symlink_to(actual)
            actual.write_bytes(original)
            actual.chmod(0o640)
        if kind=="partial":
            test.env["FIXTURE_PARTIAL_COPY"]="1"
        if kind=="late-launcher":
            worker=test.root/"modules/workflow/opencode-runtime/install.py"
            with worker.open("a") as stream:
                stream.write('\n(Path(os.environ["PROTEUS_BIN_DIR"])/"proteus").mkdir()\n')

        # Real cp for every normal operation. Fault-inject only the known synthetic
        # stock source copy (not --preserve metadata) after partially writing its dest.
        test.env["FIXTURE_ORIGINAL_CP"]=shutil.which("cp")
        executable(test.commands/"cp",r'''#!/bin/sh
case "$1" in
  */configs/fragments/codex-runtime.toml)
    if [ "$FIXTURE_PARTIAL_COPY" = 1 ]; then
       printf '%s' '# partial write' > "$2"
       printf '%s\n' 'fixture: no space left on device while copying stock fragment' >&2
       exit 74
    fi;;
esac
exec "$FIXTURE_ORIGINAL_CP" "$@"
''')
        result=test.install(script)
        current=test.runtime/"current"
        if kind=="partial":
            assert result.returncode==74,(kind,result.stdout,result.stderr)
            assert "no space left" in result.stderr
            if patched:
                assert actual.read_bytes()==original and current.resolve().name=="previous"
                assert list((test.runtime/"releases").iterdir())==[current.resolve()]
                assert not (test.root/"bin/proteus").exists()
            else:
                assert actual.read_bytes()==partial and current.resolve().name!="previous"
        elif kind=="late-launcher":
            assert result.returncode!=0 and "Cannot install launcher over directory" in result.stderr,result
            assert current.resolve().name=="previous"
            assert actual.read_bytes()==original
        elif kind=="directory":
            if patched:
                assert result.returncode!=0 and "non-file" in result.stderr,result
                assert current.resolve().name=="previous"
                assert list(destination.iterdir())==[]
            else:
                assert result.returncode==0 and current.resolve().name!="previous"
                assert (destination/rel.name).read_bytes()==source_content
        else:
            assert result.returncode==0 and current.resolve().name!="previous",result
            assert actual.read_bytes()==source_content
            assert destination.is_symlink()==(kind=="symlink")
        assert named.read_bytes()==b"# user-owned untouched named profile\n"
        if actual.is_file():
            assert stat.S_IMODE(actual.stat().st_mode)==0o640
        assert not list(destination.parent.glob(".proteus-asset.*"))
        print("fixed" if patched else "stock",kind,"PASS",flush=True)
    finally:
        test.doCleanups()

with tempfile.TemporaryDirectory(prefix="proteus-install-asset-fixture-") as scratch:
    checkout=Path(scratch)/"checkout"
    checkout.mkdir()
    (checkout/"configs").symlink_to(base/"configs",target_is_directory=True)
    (checkout/"scripts").mkdir()
    for name in ("build_module.py","sources.py"):
        (checkout/"scripts"/name).symlink_to(base/"scripts"/name)
    (checkout/"repositories.json").symlink_to(base/"repositories.json")
    shutil.copyfile(fixed,checkout/"install.sh")
    for kind in ("partial","directory","normal","symlink","late-launcher"):
        check(base/"install.sh",False,kind)
        check(checkout/"install.sh",True,kind)
    shutil.copyfile(suite_src,checkout/"scripts"/suite_src.name)
    checked=runpy.run_path(str(checkout/"scripts"/suite_src.name))["InstallStagingTests"]
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(checked)
    result=unittest.TextTestRunner(verbosity=1).run(suite)
    assert result.wasSuccessful()

