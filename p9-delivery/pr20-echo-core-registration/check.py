#!/usr/bin/env python3
"""Register and call the existing verified Echo ZIP in a new disposable Core profile."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import secrets
import select
import shutil
import zipfile
import subprocess
import tempfile
import tomllib
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import ProxyHandler, Request, build_opener

CORE_TREE = "a08def9163b5e82efbce95de0da8e745deb2f4c9"
PACKAGE = "proteus-rust-tool-example"
RUNTIME_SHA = "1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048"
BINARY = "5da98bf9a884b46a7d51d477e9948ceb85ad023e8551c459b6a0ea475dfd9dc9"
MANIFEST = "2ac7f1a4fff077744e6abe0d6f4d99cb24cd794bad937891cff7ef93ae4b9929"
INPUTS = {
    "core": "3797593002b2919769045373ad1ad0c82f2cafab536f65fbfaaea9a7ac888358",
    "reference": "2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c",
    "storage": "cd13bed8bcaf8cbdec33db9e7eff2f759e06009e539b926bb84129c329e4da10",
}


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


@contextmanager
def server(command, env, work, session):
    token = secrets.token_hex(24)
    args = command + ["--resume-session", str(session), "server", "http", "--host", "127.0.0.1",
                      "--port", "0", "--token", token, "--ready-stdout"]
    route = "/config/builder?" + urlencode({"session_dir": str(session)})
    client = build_opener(ProxyHandler({}))
    with tempfile.TemporaryFile(dir=work) as err, subprocess.Popen(
            args, env=env, cwd=work, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=err, text=True) as proc:
        try:
            check(select.select([proc.stdout], [], [], 15)[0], "HTTP readiness timed out")
            ready = json.loads(proc.stdout.readline())
            origin = urlsplit(ready["origin"])
            check(ready["type"] == "http_ready" and origin.scheme == "http"
                  and origin.hostname == "127.0.0.1", "expected local HTTP origin")

            def request(path=route, body=None):
                req = Request(ready["origin"] + path, headers={
                    "Authorization": "Bearer " + token,
                    "Content-Type": "application/json",
                }, data=None if body is None else json.dumps(body).encode())
                try:
                    with client.open(req, timeout=15) as response:
                        return response.status, json.load(response)
                except HTTPError as error:
                    return error.code, json.load(error)

            yield request
            check(request("/shutdown", {})[0] == 200, "graceful shutdown rejected")
            check(proc.wait(timeout=15) == 0, "unclean server shutdown")
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=4)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("zip", "archive-receipt", "core", "core-source", "reference", "storage", "scratch"):
        parser.add_argument("--" + field, type=Path, required=True)
    a=parser.parse_args()
    for name, known in INPUTS.items():
        current=getattr(a,name).resolve(strict=True)
        assert digest(current)==known, name
        setattr(a,name,current)
    work=a.scratch.absolute()
    assert not work.exists() and not work.is_symlink()
    for place in (work.parent,Path("/tmp")):
        assert shutil.disk_usage(place).free>2**31+8*2**20
    archive_proof=json.loads(a.archive_receipt.read_bytes())
    assert digest(a.zip) in {r["sha256"] for r in archive_proof["archives"]}
    member_bin=f"bin/{PACKAGE}"
    member_manifest=f"share/modules/{PACKAGE}/module.json"
    assert archive_proof["payload_sha256"][member_bin]==BINARY
    assert archive_proof["payload_sha256"][member_manifest]==MANIFEST
    work.mkdir(mode=0o700)
    moved=work/"fresh-module-root"
    with zipfile.ZipFile(a.zip) as z:
        assert z.getinfo(member_bin).file_size==21332104 and z.getinfo(member_manifest).file_size<4096
        for rel in (member_bin,member_manifest):
            output=moved/rel
            output.parent.mkdir(parents=True,exist_ok=True)
            output.write_bytes(z.read(rel))
    worker=moved/member_bin
    worker.chmod(0o700)
    assert digest(worker)==BINARY and digest(moved/member_manifest)==MANIFEST
    manifest=json.loads((moved/member_manifest).read_bytes())
    assert manifest["exports"]=={"tool":["example.echo"]} and manifest["command"]==[member_bin]
    fixture=Path(__file__).resolve().with_name("fixture-workflow.py")
    for rel in ("examples/configs/proteus.one-component.example.toml","examples/modules/component_runtime.py"):
        b=subprocess.check_output(["git","-C",str(a.core_source.resolve(strict=True)),"show",CORE_TREE+":"+rel])
        if rel.endswith(".toml"):
            profile=tomllib.loads(b.decode())
        else:
            assert hashlib.sha256(b).hexdigest()==RUNTIME_SHA
            (work/"component_runtime.py").write_bytes(b)
    shutil.copyfile(fixture,work/fixture.name)
    profile.pop("instructions",None)
    profile["components"]["reference-agent"]["command"]=str(a.reference)
    profile["components"]["session-storage"]["command"]=str(a.storage)
    profile["components"]["author-echo-workflow"]={"command":"/usr/bin/python3",
        "args":["-B",str(work/fixture.name)],"exports":{"workflow":{"state_fixture":{}}}}
    config=work/"profile.json"
    config.write_text(json.dumps(profile))
    env={key:str(work) for key in ("HOME","XDG_CONFIG_HOME","XDG_CACHE_HOME","XDG_DATA_HOME",
                                    "XDG_STATE_HOME","TMPDIR","PROTEUS_HOME")}
    env.update(PATH=os.defpath,LANG="C")
    cli=[str(a.core),"--config",str(config),"--cwd",str(work)]
    s=subprocess.run(cli+["--new-session","synthetic echo registration seed"],cwd=work,env=env,
        stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=25)
    assert s.returncode==0 and "Fake final answer." in s.stdout, (s.stdout,s.stderr)
    journal,=work.rglob("journal.jsonl")
    original=journal.read_bytes()

    def selected_tool(config_view):
        tool,=[t for t in config_view["tools"] if t["name"]=="echo"]
        assert tool["owner"]=={"component_id":PACKAGE,"module_id":"example.echo"}
        return tool

    with server(cli,env,work,journal.parent) as request:
        status,before=request()
        assert status==200 and not any(p["id"]==PACKAGE for p in before["plugins"])
        package={"id":PACKAGE,"command":[str(worker)],"exports":manifest["exports"],
                 "initial_config":{"tool":{"example.echo":{"prefix":"hello: "}}}}
        status,registered=request(body={"component_packages":[package]})
        assert status==200,registered
        assert not selected_tool(registered)["enabled"]
        assert any(p["id"]==PACKAGE and p["command"]==str(worker) for p in registered["plugins"])
        assert all(registered[k]==before[k] for k in ("tools_enabled","permission_mode","model","active_modules"))
        assert journal.read_bytes()==original
        registered_bytes=config.read_bytes()

    with server(cli,env,work,journal.parent) as request:
        status,view=request()
        assert status==200 and not selected_tool(view)["enabled"]
        assert config.read_bytes()==registered_bytes and journal.read_bytes()==original
        status,enabled=request(body={"modules":{"workflow":"state_fixture"},"tools_enabled":["echo"],"hooks":[]})
        assert status==200 and enabled["tools_enabled"]==["echo"],enabled
        assert enabled["permission_mode"]==view["permission_mode"] and enabled["model"]==view["model"]
        assert journal.read_bytes()==original
        enabled_bytes=config.read_bytes()

    for _ in range(2):
        run=subprocess.run(cli+["--new-session","call portable echo"],cwd=work,env=env,
            stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=25)
        assert run.returncode==0 and "PACKAGED ECHO hello: world" in run.stdout,(run.stdout,run.stderr)
        assert config.read_bytes()==enabled_bytes and journal.read_bytes()==original
    assert digest(worker)==BINARY
    print(json.dumps({"tree":CORE_TREE,"pins":INPUTS,"archive_sha256":digest(a.zip),
        "echo_manifest_sha256":MANIFEST,"echo_binary_sha256":BINARY,
        "registration_did_not_enable_echo":True,"cold_profile_reopen_before_explicit_selection":True,
        "enabled_tool_name":"echo","new_core_invocations_from_verified_zip_binary":2,
        "result":"hello: world","old_session_journal_unchanged":True,
        "model_and_permission_mode_unchanged":True,"desktop_install_update_tested":False},indent=2))

if __name__=="__main__":
    main()
