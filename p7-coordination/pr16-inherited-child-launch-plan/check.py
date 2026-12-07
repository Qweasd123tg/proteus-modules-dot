"""Disprove parent-only launch equivalence using the stock Core loader."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

BASE="b657bfd7cbf9f11ad3853893392ffa1afe95f492"
TREE="b657aa95ab8ef9e92f8a7f65aa19925a17960733"
CLI_SHA="ffa487ec763dea94d6c85404d5e4c4eaa527beb3d4a1b3a1370d1fe9174d9d52"
SELECTOR="#agent=/peer/reader~1leaf~0"
FLOOR=2**31

p=argparse.ArgumentParser(description=__doc__)
p.add_argument("--cli", required=True, type=Path)
p.add_argument("--scratch", required=True, type=Path)
a=p.parse_args()
cli=a.cli.resolve(strict=True)
scratch=a.scratch.resolve(strict=True)

def digest_file(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def check_disk():
    assert min(shutil.disk_usage(scratch).free,shutil.disk_usage("/tmp").free)>=FLOOR

assert digest_file(cli)==CLI_SHA
check_disk()
with tempfile.TemporaryDirectory(prefix="child-plan-",dir=scratch) as temp:
    root=Path(temp)
    cfg=root/"profile.json"
    bindings=root/"bindings.json"
    ref=str(cfg)+SELECTOR
    fake_aliases=[root/x/"bin/model-worker" for x in ("A","B")]
    for i,path in enumerate(fake_aliases):
        path.parent.mkdir(parents=True)
        path.write_text(f"Inert fixture {i}; not a model executable.\n")
        path.chmod(0o400)
    assert fake_aliases[0].name==fake_aliases[1].name
    stable={
        "profile":{"name":"child-plan-dependency-witness"},
        "include":"bindings.json",
        "models":{"fixture":{"provider":"fake","model":"synthetic"}},
        "model":"fixture",
        "agent_control":{"roles":[
            {"name":"peer","description":"Synthetic role", "config":{
                "agent_control":{"roles":[
                    {"name":"reader/leaf~","description":"Nested synthetic role",
                     "config":{"tools":{"enabled":[]}}}]} }}]}}
    cfg.write_text(json.dumps(stable))
    profile_hash=digest_file(cfg)
    inert_hashes=[digest_file(path) for path in fake_aliases]
    env={key:str(root) for key in ("HOME","XDG_CONFIG_HOME","XDG_CACHE_HOME","XDG_DATA_HOME","XDG_STATE_HOME","PROTEUS_HOME","TMPDIR")}
    env.update(PATH="/usr/bin:/bin", LC_ALL="C.UTF-8")
    args=[str(cli),"--config",ref,"--cwd",str(root),"inspect","plan","--format","json"]
    observed=[]
    for path in fake_aliases:
        check_disk()
        new={"components":{"model_shared":{"command":str(path),"exports":{"model":{"fake":{}}}}}}
        bindings.write_text(json.dumps(new))
        ran=subprocess.run(args,cwd=root,env=env,stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=10)
        assert ran.returncode==0,(ran.returncode,ran.stderr,ran.stdout)
        plan=json.loads(ran.stdout)
        assert plan["config_path"]==ref
        assert (plan["model"]["provider"],plan["model"]["name"])==("fake","synthetic"),plan["model"]
        component,=plan["components"]
        assert component["id"]=="model_shared" and component["command"]==str(path),component
        export,=component["exports"]
        assert (export["slot"],export["module_id"],export["use_state"])==("model","fake","selected"),export
        observed.append((plan,new))
    aplan,acfg=observed[0]
    bplan,bcfg=observed[1]
    unchanged_cmd=aplan["components"][0]["command"]
    changed_cmd=bplan["components"][0]["command"]
    assert unchanged_cmd!=changed_cmd
    bplan["components"][0]["command"]=unchanged_cmd
    bcfg["components"]["model_shared"]["command"]=unchanged_cmd
    assert aplan==bplan and acfg==bcfg
    assert digest_file(cfg)==profile_hash and [digest_file(path) for path in fake_aliases]==inert_hashes
    check_disk()
    print(json.dumps({"core_upstream_base_commit":BASE,"core_candidate_tree":TREE,"cli_sha256":CLI_SHA,
                      "unchanged_nested_selector":SELECTOR,
                      "profile_file_byte_identical":True,"only_input_change":"included components.model_shared.command",
                      "only_projected_change":"components[id=model_shared].command",
                      "model_and_contract_unchanged":{"model":aplan["model"],
                          "export_contract":aplan["components"][0]["exports"][0]["contract_version"]},
                      "observed_command_suffixes":["A/bin/model-worker","B/bin/model-worker"],
                      "only_ran_inspect_plan_no_worker_exec":True,"exit_codes":[0,0]},indent=2))
