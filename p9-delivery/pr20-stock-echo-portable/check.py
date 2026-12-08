"""Package one verified external Rust starter and invoke the unpacked Tool/v7."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import zipfile

SOURCE = "83d532b72a8c0fbfa5af44930242f2a7ec94e7ec"
SOURCES = {
    "package.py": "9f48bd9797178af5b41927dbfe305b24ad499b43",
    "package_manifest.py": "b44c79afa52eea72c16c9cbf0caad8813e511071",
    "LICENSE": "da2bb1bb903cf1465b84521b4d164e7695c4f411",
}
ECHO = "fa4641c99e3ee9532d8724663343a6dfa4ad44e6d364178e651efc8926683fcc"
DRIVER = "ed5e8fabd87a511adc26fd6f36999932ee70bc0ac668508e3047ecc6f5302122"
SMOKE = "889bc58be3651613242737326991abca47290f58a7720e19b2aa74f1c01beb54"
PACKAGE = "proteus-rust-tool-example"
EXPORTS = {"tool":["example.echo"]}
VERSION = "0.1.0-alpha.2"
HERE = Path(__file__).resolve().parent

def sha_file(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def sha(data):
    return hashlib.sha256(data).hexdigest()

def git_blob(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode()+data).hexdigest()

p = argparse.ArgumentParser(description=__doc__)
for name in ("modules-repo","elf","build-receipt","conformance","smoke","output"):
    p.add_argument("--"+name,type=Path,required=True)
a=p.parse_args()
output = a.output.absolute()
assert not output.exists() and not output.is_symlink() and output.parent.is_dir()
assert shutil.disk_usage(output.parent).free > (2**31+256*2**20)
assert shutil.disk_usage("/tmp").free > (2**31+8*2**20)
elf = a.elf.resolve(strict=True)
proof = a.build_receipt.read_bytes()
assert git_blob(proof) == "d33971e17796ec2b0042e565738d3f7cb85467b7"  # independently published build
assert sha_file(elf) == ECHO and ECHO.encode() in proof
assert sha_file(a.conformance) == DRIVER and DRIVER.encode() in proof
assert b"59da60a35929b6ab73550ee39c4f07f3bfa513a1" in proof
assert sha_file(a.smoke) == SMOKE

output.mkdir(mode=0o700)
fixture = output/"packager"
fixture.mkdir()
for name,want in SOURCES.items():
    data = subprocess.check_output(["git","-C",str(a.modules_repo.resolve(strict=True)),"show",
                                   f"{SOURCE}:{name}"],timeout=10)
    assert git_blob(data)==want, name
    (fixture/name).write_bytes(data)

implementation = fixture/"components/echo"
implementation.mkdir(parents=True)
manifest = implementation/"Cargo.toml"
manifest.write_text(f"""[package]
name = "{PACKAGE}"
version = "{VERSION}"
edition = "2024"

[package.metadata.proteus]
id = "{PACKAGE}"
implementation = "components/echo"
""")
(implementation/"exports.json").write_text(json.dumps(EXPORTS)+"\n")
provenance = (HERE/"PROVENANCE.md").read_bytes()
(implementation/"PROVENANCE.md").write_bytes(provenance)
index = fixture/"dist/.artifacts/dev.json"
index.parent.mkdir(parents=True)
index.write_text(json.dumps({"packages":{PACKAGE:{
    "manifest":str(manifest),"executable":str(elf),"binary":PACKAGE,
    "exports":EXPORTS,"version":VERSION,"sha256":ECHO,
}}})+"\n")

archives = output/"archives"
env = {key:str(output) for key in ("HOME","TMPDIR","XDG_CONFIG_HOME","XDG_CACHE_HOME","XDG_STATE_HOME")}
env.update(PATH="/usr/bin:/bin",LC_ALL="C.UTF-8",CARGO_NET_OFFLINE="true")
subprocess.run([sys.executable,"-IB",str(fixture/"package.py"),"--no-build",
                "--profile","dev","--package",PACKAGE,"--output",str(archives)],cwd=fixture,env=env,
               timeout=25,check=True,capture_output=True)
archive, = archives.glob("*.zip")
module = f"share/modules/{PACKAGE}"
elf_name = f"bin/{PACKAGE}"
expected = {elf_name,f"{module}/module.json",
            f"{module}/licenses/PROVENANCE.md",f"{module}/licenses/LICENSE"}
relocated = output/"recipient-portable-module"
relocated.mkdir()
with zipfile.ZipFile(archive) as archive_file:
    assert sorted(archive_file.namelist()) == sorted(expected)
    assert archive_file.getinfo(elf_name).file_size == elf.stat().st_size
    assert stat.S_ISREG(archive_file.getinfo(elf_name).external_attr >> 16)
    assert archive_file.getinfo(elf_name).external_attr >> 16 & stat.S_IXUSR
    manifest_zip = archive_file.read(f"{module}/module.json")
    assert json.loads(manifest_zip)=={"id":PACKAGE,"version":VERSION,
        "command":[elf_name],"exports":EXPORTS,"sha256":ECHO}
    assert archive_file.read(f"{module}/licenses/PROVENANCE.md") == provenance
    assert archive_file.read(f"{module}/licenses/LICENSE") == (fixture/"LICENSE").read_bytes()
    samples = {}
    for name in sorted(expected):
        assert archive_file.getinfo(name).file_size <= max(elf.stat().st_size, 4096)
        contents = archive_file.read(name)
        samples[name] = sha(contents)
        out = relocated/name
        out.parent.mkdir(parents=True,exist_ok=True)
        out.write_bytes(contents)
    (relocated/elf_name).chmod(0o700)
assert sha_file(relocated/elf_name)==ECHO
smoke = subprocess.run([sys.executable,"-IB",str(a.smoke.resolve(strict=True)),"--conformance",
                        str(a.conformance.resolve(strict=True)),"--module",str(relocated/elf_name)],
                       cwd=relocated,env=env,capture_output=True,text=True,timeout=25,check=True)
assert "invocation and schema error passed" in smoke.stdout, smoke.stdout
report = {"verified_starter_sdk":"59da60a35929b6ab73550ee39c4f07f3bfa513a1",
          "starter_source":"058bf7ffea5f9e2a661028f47318dd9da84c7d3b",
          "packaging_profile":"dev","modules_source":SOURCE,"modules_git_blobs":SOURCES, "archive_sha256":sha_file(archive),
          "archive_bytes":archive.stat().st_size,"payload_sha256":samples,
          "conformance_sha256":DRIVER,"smoke_sha256":SMOKE,
          "tool_v7_positive_and_invalid_schema_checked_on_relocated_zip_binary":True,
          "official_package_py_no_build":True,"independent_binary_pin_checked":True,
          "provenance_copied_but_not_authenticated_by_module_manifest":True,
          "runtime_profile_registered_or_activated":False,"product_installer_launched":False}
print(json.dumps(report,indent=2,sort_keys=True))
