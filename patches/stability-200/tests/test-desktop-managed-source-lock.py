#!/usr/bin/env python3
import difflib, json, os, shutil, subprocess, sys, tempfile, time
from pathlib import Path
OLD="\"\"\"Resolve build sources and copy tracked slices of their worktrees.\"\"\"\nfrom contextlib import contextmanager\nfrom itertools import groupby\nimport json\nimport os\nfrom pathlib import Path\nimport re\nimport shutil\nimport subprocess\nimport tempfile\n\nROOT = Path(__file__).resolve().parent.parent\n\n\ndef run_logged(args, cwd=ROOT, **kwargs):\n    command = list(map(str, args))\n    print(\"+\", \" \".join(command), flush=True)\n    subprocess.run(command, cwd=cwd, check=True, **kwargs)\n\n\ndef checkout_path(build, name):\n    \"\"\"Return the checkout shared by dev fallback, pinned CI and release smoke.\"\"\"\n    return build / \"sources\" / name\n\n\ndef release_source_path(value, name):\n    \"\"\"An absent release override has a default; an empty override must never select cwd.\"\"\"\n    if value == \"\":\n        raise SystemExit(f\"{name} is empty; unset it to use the default pinned checkout or specify a directory.\")\n    return Path(value)\n\n\ndef _run_git(args, cwd):\n    subprocess.run(args, cwd=cwd, check=True)\n\n\n@contextmanager\ndef source_checkout(destination, spec, *, run=_run_git):\n    \"\"\"Yield (checkout, fresh), publishing a new checkout only after success.\"\"\"\n    destination.parent.mkdir(parents=True, exist_ok=True)\n    if destination.exists():\n        yield destination, False\n        return\n    url = spec[\"url\"]\n    with tempfile.TemporaryDirectory(dir=destination.parent) as temporary:\n        staged = Path(temporary) / \"checkout\"\n        run([\"git\", \"init\", \"--quiet\", \"--object-format=sha1\", staged], Path(temporary))\n        run([\"git\", \"remote\", \"add\", \"origin\", url], staged)\n        yield staged, True\n        staged.rename(destination)\n\n\ndef require_source_pin(name, spec):\n    \"\"\"A release pin identifies one exact commit, not a movable Git revision.\"\"\"\n    revision = spec.get(\"rev\")\n    if not isinstance(revision, str) or not re.fullmatch(r\"[0-9a-f]{40}\", revision):\n        raise SystemExit(f\"{name} must pin a full commit SHA\")\n    return revision\n\n\ndef _commit_available(path, revision, *, pinned):\n    # A local development ref may peel a tag; a release manifest records the\n    # exact commit ID and must not silently use a different object's name.\n    ref = revision if pinned else revision + \"^{commit}\"\n    result = subprocess.run([\"git\", \"cat-file\", \"-t\", ref], cwd=path,\n                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)\n    if result.returncode:\n        return False\n    if pinned and result.stdout != b\"commit\\n\":\n        raise SystemExit(f\"Pinned revision {revision} is not a commit object: {path}\")\n    return True\n\n\ndef fetch_revision(path, revision, *, shallow, pinned, run=_run_git):\n    \"\"\"Fetch from the configured origin; a pin must name a commit, not a tag object.\"\"\"\n    depth = [\"--depth=1\"] if shallow else []\n    run([\"git\", \"fetch\", *depth, \"origin\", revision], path)\n    if pinned and not _commit_available(path, revision, pinned=True):\n        raise SystemExit(f\"Missing pinned commit {revision}: {path}\")\n\n\ndef source_resolver(*, pinned=False):\n    \"\"\"Bind a group of component lookups to one repositories.json revision.\"\"\"\n    specs = json.loads((ROOT / \"repositories.json\").read_text())\n    return lambda name: _resolve(name, specs[name], pinned=pinned)\n\n\ndef resolve(name, *, pinned=False):\n    return source_resolver(pinned=pinned)(name)\n\n\ndef _resolve(name, spec, *, pinned):\n    override = os.environ.get(spec[\"env\"])\n    if override and not pinned:\n        path = Path(override).expanduser().resolve()\n        if not (path / spec[\"marker\"]).is_file():\n            raise SystemExit(f\"Invalid {spec['env']}: {path}\")\n        return path\n    local = ROOT / spec[\"local\"]\n    if not pinned:\n        local = local.resolve()\n        if (local / spec[\"marker\"]).is_file():\n            return local\n    revision = require_source_pin(name, spec) if pinned else spec[\"rev\"]\n    path = checkout_path(ROOT / \"build\", name)\n    with source_checkout(path, spec) as (checkout, fresh):\n        if fresh or not _commit_available(checkout, revision, pinned=pinned):\n            # First fetch is shallow. Preserve full development clones on updates.\n            shallow = fresh or (pinned and subprocess.check_output(\n                [\"git\", \"rev-parse\", \"--is-shallow-repository\"], cwd=checkout,\n            ).strip() == b\"true\")\n            fetch_revision(checkout, revision, shallow=shallow, pinned=pinned)\n        # Only the presence of a tracked change matters; filenames are not text.\n        if pinned and not fresh and subprocess.check_output(\n            [\"git\", \"status\", \"--porcelain\", \"-z\", \"--no-renames\", \"--untracked-files=no\"], cwd=checkout,\n        ):\n            raise SystemExit(f\"Tracked changes in pinned source checkout: {checkout}\")\n        subprocess.run([\"git\", \"checkout\", \"--detach\", revision], cwd=checkout, check=True,\n                       stdout=subprocess.DEVNULL)\n    return path\n\n\ndef copy_tracked(repository, source, target, *, required=True):\n    \"\"\"Use tracked names but copy current worktree bytes and file metadata.\"\"\"\n    source = Path(source)\n    tracked = subprocess.check_output(\n        [\"git\", \"ls-files\", \"-z\", \"--\", str(source)], cwd=repository,\n    )\n    if required and not tracked:\n        raise SystemExit(f\"No tracked module sources found in {repository / source}\")\n    # Unmerged index stages are adjacent names for the same worktree file.\n    names = (match[0] for match in re.finditer(rb\"[^\\0]+\", tracked))\n    paths = (Path(os.fsdecode(name)) for name, _ in groupby(names))\n    copies = ((repository / path, target / path.relative_to(source)) for path in paths)\n    for directory, entries in groupby(copies, key=lambda pair: pair[1].parent):\n        directory.mkdir(parents=True, exist_ok=True)\n        for source_file, destination in entries:\n            shutil.copy2(source_file, destination)\n"
NEW="\"\"\"Resolve build sources and copy tracked slices of their worktrees.\"\"\"\nfrom contextlib import contextmanager\nfrom itertools import groupby\nimport json\nimport os\nfrom pathlib import Path\nimport re\nimport shutil\nimport subprocess\nimport tempfile\n\nROOT = Path(__file__).resolve().parent.parent\n\n\ndef run_logged(args, cwd=ROOT, **kwargs):\n    command = list(map(str, args))\n    print(\"+\", \" \".join(command), flush=True)\n    subprocess.run(command, cwd=cwd, check=True, **kwargs)\n\n\ndef checkout_path(build, name):\n    \"\"\"Return the checkout shared by dev fallback, pinned CI and release smoke.\"\"\"\n    return build / \"sources\" / name\n\n\ndef release_source_path(value, name):\n    \"\"\"An absent release override has a default; an empty override must never select cwd.\"\"\"\n    if value == \"\":\n        raise SystemExit(f\"{name} is empty; unset it to use the default pinned checkout or specify a directory.\")\n    return Path(value)\n\n\ndef _run_git(args, cwd):\n    subprocess.run(args, cwd=cwd, check=True)\n\n\n@contextmanager\ndef source_checkout(destination, spec, *, run=_run_git):\n    \"\"\"Prepare one managed checkout at a time, publishing only a complete clone.\"\"\"\n    import fcntl\n\n    destination.parent.mkdir(parents=True, exist_ok=True)\n    # Keep this sibling inode after release: waiters and new builds must lock the same file.\n    lock_path = destination.parent / f\".{destination.name}.checkout.lock\"\n    with lock_path.open(\"a\") as lock:\n        fcntl.flock(lock, fcntl.LOCK_EX)\n        if destination.exists():\n            yield destination, False\n            return\n        url = spec[\"url\"]\n        with tempfile.TemporaryDirectory(dir=destination.parent) as temporary:\n            staged = Path(temporary) / \"checkout\"\n            run([\"git\", \"init\", \"--quiet\", \"--object-format=sha1\", staged], Path(temporary))\n            run([\"git\", \"remote\", \"add\", \"origin\", url], staged)\n            yield staged, True\n            staged.rename(destination)\n\n\ndef require_source_pin(name, spec):\n    \"\"\"A release pin identifies one exact commit, not a movable Git revision.\"\"\"\n    revision = spec.get(\"rev\")\n    if not isinstance(revision, str) or not re.fullmatch(r\"[0-9a-f]{40}\", revision):\n        raise SystemExit(f\"{name} must pin a full commit SHA\")\n    return revision\n\n\ndef _commit_available(path, revision, *, pinned):\n    # A local development ref may peel a tag; a release manifest records the\n    # exact commit ID and must not silently use a different object's name.\n    ref = revision if pinned else revision + \"^{commit}\"\n    result = subprocess.run([\"git\", \"cat-file\", \"-t\", ref], cwd=path,\n                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)\n    if result.returncode:\n        return False\n    if pinned and result.stdout != b\"commit\\n\":\n        raise SystemExit(f\"Pinned revision {revision} is not a commit object: {path}\")\n    return True\n\n\ndef fetch_revision(path, revision, *, shallow, pinned, run=_run_git):\n    \"\"\"Fetch from the configured origin; a pin must name a commit, not a tag object.\"\"\"\n    depth = [\"--depth=1\"] if shallow else []\n    run([\"git\", \"fetch\", *depth, \"origin\", revision], path)\n    if pinned and not _commit_available(path, revision, pinned=True):\n        raise SystemExit(f\"Missing pinned commit {revision}: {path}\")\n\n\ndef source_resolver(*, pinned=False):\n    \"\"\"Bind a group of component lookups to one repositories.json revision.\"\"\"\n    specs = json.loads((ROOT / \"repositories.json\").read_text())\n    return lambda name: _resolve(name, specs[name], pinned=pinned)\n\n\ndef resolve(name, *, pinned=False):\n    return source_resolver(pinned=pinned)(name)\n\n\ndef _resolve(name, spec, *, pinned):\n    override = os.environ.get(spec[\"env\"])\n    if override and not pinned:\n        path = Path(override).expanduser().resolve()\n        if not (path / spec[\"marker\"]).is_file():\n            raise SystemExit(f\"Invalid {spec['env']}: {path}\")\n        return path\n    local = ROOT / spec[\"local\"]\n    if not pinned:\n        local = local.resolve()\n        if (local / spec[\"marker\"]).is_file():\n            return local\n    revision = require_source_pin(name, spec) if pinned else spec[\"rev\"]\n    path = checkout_path(ROOT / \"build\", name)\n    with source_checkout(path, spec) as (checkout, fresh):\n        if fresh or not _commit_available(checkout, revision, pinned=pinned):\n            # First fetch is shallow. Preserve full development clones on updates.\n            shallow = fresh or (pinned and subprocess.check_output(\n                [\"git\", \"rev-parse\", \"--is-shallow-repository\"], cwd=checkout,\n            ).strip() == b\"true\")\n            fetch_revision(checkout, revision, shallow=shallow, pinned=pinned)\n        # Only the presence of a tracked change matters; filenames are not text.\n        if pinned and not fresh and subprocess.check_output(\n            [\"git\", \"status\", \"--porcelain\", \"-z\", \"--no-renames\", \"--untracked-files=no\"], cwd=checkout,\n        ):\n            raise SystemExit(f\"Tracked changes in pinned source checkout: {checkout}\")\n        subprocess.run([\"git\", \"checkout\", \"--detach\", revision], cwd=checkout, check=True,\n                       stdout=subprocess.DEVNULL)\n    return path\n\n\ndef copy_tracked(repository, source, target, *, required=True):\n    \"\"\"Use tracked names but copy current worktree bytes and file metadata.\"\"\"\n    source = Path(source)\n    tracked = subprocess.check_output(\n        [\"git\", \"ls-files\", \"-z\", \"--\", str(source)], cwd=repository,\n    )\n    if required and not tracked:\n        raise SystemExit(f\"No tracked module sources found in {repository / source}\")\n    # Unmerged index stages are adjacent names for the same worktree file.\n    names = (match[0] for match in re.finditer(rb\"[^\\0]+\", tracked))\n    paths = (Path(os.fsdecode(name)) for name, _ in groupby(names))\n    copies = ((repository / path, target / path.relative_to(source)) for path in paths)\n    for directory, entries in groupby(copies, key=lambda pair: pair[1].parent):\n        directory.mkdir(parents=True, exist_ok=True)\n        for source_file, destination in entries:\n            shutil.copy2(source_file, destination)\n"
STOCK_TESTS="\"\"\"Source selection with no Git subprocesses or remote lookup.\"\"\"\nimport json\nimport os\nfrom pathlib import Path\nimport subprocess\nimport tempfile\nimport unittest\nfrom unittest.mock import call, patch\n\nimport sources\n\n\nclass SourceResolutionTests(unittest.TestCase):\n    def test_related_selections_use_one_manifest_but_the_next_build_sees_edits(self):\n        with tempfile.TemporaryDirectory() as tmp, patch.object(sources, \"ROOT\", Path(tmp)), patch.dict(os.environ, clear=True):\n            root = Path(tmp)\n            manifest = root / \"repositories.json\"\n            for name in (\"left\", \"right\"):\n                (root / name).mkdir()\n                (root / name / \"marker\").touch()\n            def select(directory):\n                spec = {\"env\": \"PROTEUS_TEST_INPUT\", \"local\": directory, \"marker\": \"marker\"}\n                manifest.write_text(json.dumps(dict.fromkeys((\"modules\", \"extensions\"), spec)))\n\n            select(\"left\")\n            lookup = sources.source_resolver()\n            self.assertEqual(lookup(\"modules\"), root / \"left\")\n            select(\"right\")\n            self.assertEqual(lookup(\"extensions\"), root / \"left\")\n            self.assertEqual(sources.resolve(\"extensions\"), root / \"right\")\n\n    def test_malformed_delivery_pin_does_not_touch_git_or_create_checkout(self):\n        for entry in ({\"rev\": \"main\"}, {\"rev\": \"1234abcd\"}, {\"rev\": \"A\" * 40},\n                      {\"rev\": \"a\" * 39 + \"z\"}, {\"rev\": 42}, {\"rev\": None}, {}):\n            with self.subTest(entry=entry), tempfile.TemporaryDirectory() as temporary:\n                root = Path(temporary)\n                (root / \"repositories.json\").write_text(json.dumps({\"extensions\": {\n                    \"env\": \"PROTEUS_TEST_EXTENSIONS\", \"local\": \"sibling\",\n                    \"marker\": \"Cargo.toml\", \"url\": \"file:///not-fetched\", **entry,\n                }}))\n                with (\n                    patch.object(sources, \"ROOT\", root),\n                    patch.object(subprocess, \"run\", side_effect=AssertionError(\"Git called\")) as git,\n                    patch.object(subprocess, \"check_output\", side_effect=AssertionError(\"Git status called\")) as status,\n                    self.assertRaisesRegex(SystemExit, \"extensions must pin a full commit SHA\"),\n                ):\n                    sources.resolve(\"extensions\", pinned=True)\n                git.assert_not_called()\n                status.assert_not_called()\n                self.assertFalse((root / \"build\").exists())\n\n    def test_unpinned_override_does_not_need_a_delivery_pin(self):\n        with tempfile.TemporaryDirectory() as temporary:\n            root = Path(temporary)\n            local = root / \"an ordinary worktree\"\n            local.mkdir()\n            (local / \"Cargo.toml\").touch()\n            (root / \"repositories.json\").write_text(json.dumps({\"extensions\": {\n                \"env\": \"PROTEUS_TEST_EXTENSIONS\", \"local\": \"sibling\", \"marker\": \"Cargo.toml\",\n                \"rev\": \"development-branch\",\n            }}))\n            with (patch.object(sources, \"ROOT\", root),\n                  patch.dict(os.environ, {\"PROTEUS_TEST_EXTENSIONS\": str(local)}),\n                  patch.object(subprocess, \"run\") as git):\n                self.assertEqual(sources.resolve(\"extensions\"), local)\n            git.assert_not_called()\n\n    def test_pinned_cached_source_does_not_inspect_the_development_sibling(self):\n        with tempfile.TemporaryDirectory() as temporary:\n            root = Path(temporary)\n            checkout = root / \"build/sources/extensions\"\n            checkout.mkdir(parents=True)\n            sibling = root / \"development-sibling\"\n            sibling.symlink_to(sibling.name)\n            revision = \"1\" * 40\n            (root / \"repositories.json\").write_text(json.dumps({\"extensions\": {\n                \"env\": \"PROTEUS_TEST_EXTENSIONS\",\n                \"local\": sibling.name,\n                \"marker\": \"Cargo.toml\",\n                \"rev\": revision,\n            }}))\n            with (\n                patch.object(sources, \"ROOT\", root),\n                patch.object(Path, \"resolve\", autospec=True, side_effect=Path.resolve) as resolve,\n                patch.object(subprocess, \"run\", return_value=subprocess.CompletedProcess([], 0, stdout=b\"commit\\n\")) as git,\n                patch.object(subprocess, \"check_output\", return_value=b\"\") as status,\n                patch.dict(os.environ, {\"PROTEUS_TEST_EXTENSIONS\": str(root / \"override\")}),\n            ):\n                self.assertEqual(sources.resolve(\"extensions\", pinned=True), checkout)\n\n        resolve.assert_not_called()\n        status.assert_called_once_with(\n            [\"git\", \"status\", \"--porcelain\", \"-z\", \"--no-renames\", \"--untracked-files=no\"], cwd=checkout)\n        self.assertEqual(git.call_args_list, [\n            call([\"git\", \"cat-file\", \"-t\", revision], cwd=checkout,\n                 stdout=subprocess.PIPE, stderr=subprocess.DEVNULL),\n            call([\"git\", \"checkout\", \"--detach\", revision], cwd=checkout,\n                 check=True, stdout=subprocess.DEVNULL),\n        ])\n"

REAL_GIT=shutil.which("git")
assert REAL_GIT
PY=sys.executable
PATCH="diff --git a/scripts/sources.py b/scripts/sources.py\n"+"".join(difflib.unified_diff(
  OLD.splitlines(True), NEW.splitlines(True), fromfile="a/scripts/sources.py", tofile="b/scripts/sources.py"))
CLI=r"""
import os,sys
from pathlib import Path
sys.path.insert(0, str(Path(os.environ["CASE"])/"desktop/scripts"))
import sources
(Path(os.environ["CASE"])/(os.environ["ROLE"]+".started")).touch()
if os.environ.get("PREPARE_RELEASE")=="1" and os.environ["ROLE"]=="first":
    import release
    os.environ["GITHUB_ENV"]=str(Path(os.environ["CASE"])/"release.env")
    release.prepare()
else:
    print("SOURCE", sources.resolve(os.environ["NAME"], pinned=True), flush=True)
"""
GIT_SPY=r"""#!/usr/bin/env python3
import os,sys,subprocess,time
from pathlib import Path
base=Path(os.environ["CASE"])
role=os.environ["ROLE"]
real=os.environ["REAL_GIT"]
args=sys.argv[1:]
if args[:1] == ["fetch"]:
    with (base/"fetches").open("a") as f:
        print(role, file=f, flush=True)
    r=subprocess.run([real,*args])
    if r.returncode==0 and role=="first" and not (base/"resume").exists():
        (base/"first.fetched").touch()
        end=time.monotonic()+14
        while not (base/"resume").exists():
            assert time.monotonic()<end, "test didn't resume first after fetch"
            time.sleep(.01)
    sys.exit(r.returncode)
os.execv(real,[real,*args])
"""

def check(args, cwd, env=None):
    r=subprocess.run(args,cwd=cwd,env=env,text=True,capture_output=True,timeout=12)
    assert r.returncode==0,(args,r)
    return r.stdout.strip()

def wait_for(fn, label, timeout=8):
    until=time.monotonic()+timeout
    while not fn():
        assert time.monotonic()<until, label
        time.sleep(.01)

def setup(base, patched):
    base.mkdir()
    home=base/"fixture home"
    home.mkdir()
    env={**os.environ,"HOME":str(home),"GIT_CONFIG_NOSYSTEM":"1","GIT_CONFIG_GLOBAL":"/dev/null",
         "GIT_TERMINAL_PROMPT":"0","GIT_ALLOW_PROTOCOL":"file",
         "CASE":str(base),"REAL_GIT":REAL_GIT, "PYTHONDONTWRITEBYTECODE":"1"}
    origin=base/"different source root"
    origin.mkdir()
    check([REAL_GIT,"init","-q","--object-format=sha1"],origin,env)
    (origin/"Cargo.toml").write_text("[package]\nname='normal-local-fixture'\n")
    check([REAL_GIT,"add","Cargo.toml"],origin,env)
    check([REAL_GIT,"-c","user.name=Fixture","-c","user.email=fixture@example.invalid","commit","-qm","working source"],origin,env)
    sha=check([REAL_GIT,"rev-parse","HEAD"],origin,env)
    desktop=base/"desktop"
    scripts=desktop/"scripts"
    scripts.mkdir(parents=True)
    origins=Path("/tmp/proteus-200-w19.gw2Hz3/pax-tests")
    for path in origins.glob("*.py"):
        if path.name!="sources.py" and not path.name.startswith("test_"):
            shutil.copy2(path,scripts/path.name)
    (scripts/"sources.py").write_text(NEW if patched else OLD)
    (scripts/"test_release_source_resolution.py").write_text(STOCK_TESTS)
    specs={name:{"env":"TEST_PROTEUS_"+name.upper(),"marker":"Cargo.toml",
                 "local":"absent "+name,"url":origin.as_uri(),"rev":sha}
           for name in ("harness","extensions")}
    (desktop/"repositories.json").write_text(json.dumps(specs))
    bin_=base/"bin"
    bin_.mkdir()
    git=bin_/"git"
    git.write_text(GIT_SPY)
    git.chmod(0o755)
    env["PATH"]=str(bin_)+":"+os.environ["PATH"]
    return env, desktop, sha

def invoke(base,env,role,name="harness"):
    return subprocess.Popen([PY,"-c",CLI],cwd=base,env={**env,"ROLE":role,"NAME":name},
             stdout=subprocess.PIPE, stderr=subprocess.PIPE,text=True)

def join(process):
    out,err=process.communicate(timeout=12)
    return process.returncode,out,err

def cold_parallel(base,patched,repeat,release_first=False):
    env,desktop,sha=setup(base,patched)
    if release_first: env['PREPARE_RELEASE']='1'
    destination=desktop/"build/sources/harness"
    other=desktop/"build/sources/extensions"
    first=invoke(base,env,"first")
    second=independent=None
    try:
        wait_for((base/"first.fetched").exists,"first fetch didn't arrive")
        # Hold after successful real Git fetch, before the first clone can be published.
        assert not destination.exists()
        second=invoke(base,env,"second")
        wait_for((base/"second.started").exists,"second process didn't enter production resolver")
        independent=invoke(base,env,"other","extensions")
        others=join(independent)
        assert others[0]==0 and other.exists() and check([REAL_GIT,"rev-parse","HEAD"],other,env)==sha,others
        if patched:
            assert second.poll() is None,"same pinned component completed before first finished"
            assert "second" not in (base/"fetches").read_text().splitlines()
            assert not destination.exists(),"directory exposed before publication"
            (base/"resume").touch()
            one,two=join(first),join(second)
            assert one[0]==two[0]==0,(one,two)
            assert (base/"fetches").read_text().splitlines()==(["first","other","first"] if release_first else ["first","other"])
        else:
            two=join(second)
            assert two[0]==0,two
            assert destination.exists(),"second clone expected to be the published winner"
            (base/"resume").touch()
            one=join(first)
            assert one[0]!=0 and ("ENOTEMPTY" in one[2] or "Directory not empty" in one[2] or "File exists" in one[2]),one
            assert sorted((base/"fetches").read_text().splitlines())==["first","other","second"]
        assert check([REAL_GIT,"rev-parse","HEAD"],destination,env)==sha
        if release_first:
            record=base/"release.env"
            if patched:
                assert record.read_text().splitlines()==[f"TEST_PROTEUS_HARNESS={destination}",f"TEST_PROTEUS_EXTENSIONS={other}"]
            else:
                assert not record.exists()
        assert check([REAL_GIT,"status","--porcelain"],destination,env)==""
        assert (destination/"Cargo.toml").read_text().startswith("[package]")
        assert not any(p.is_dir() and p.name not in {"harness","extensions"} for p in destination.parent.iterdir())
        print(f"cold same pin [{repeat}] {'patched' if patched else 'stock'} = {one[0]}/{two[0]}, actual fetches: {(base/'fetches').read_text().split()}; unrelated component did not wait")
    finally:
        (base/"resume").touch()
        for child in (first,second,independent):
            if child is not None and child.poll() is None:
                child.kill()
                child.communicate()

def rejection_and_retry(base):
    env,desktop,sha=setup(base,True)
    manifest=desktop/"repositories.json"
    original=manifest.read_text()
    val=json.loads(original)
    val["harness"]["rev"]="1"*40
    manifest.write_text(json.dumps(val))
    failed=join(invoke(base,env,"bad-pin"))
    dest=desktop/"build/sources/harness"
    assert failed[0]!=0 and not dest.exists(),failed
    assert not any(p.is_dir() for p in dest.parent.iterdir())
    manifest.write_text(original)
    retried=join(invoke(base,env,"retry"))
    assert retried[0]==0 and check([REAL_GIT,"rev-parse","HEAD"],dest,env)==sha,retried
    (dest/"Cargo.toml").write_text("intentional local edit")
    dirty=join(invoke(base,env,"dirty"))
    assert dirty[0]!=0 and "Tracked changes" in dirty[2] and (dest/"Cargo.toml").read_text()=="intentional local edit",dirty
    assert (base/"fetches").read_text().splitlines()==["bad-pin","retry"]
    print("failed fetch leaves no incomplete checkout, releases lock; retry succeeds; dirty tracked checkout untouched")

p=Path(__file__).with_name("desktop-lock-managed-source-preparation.patch")
p.write_text(PATCH)
with tempfile.TemporaryDirectory(prefix="desktop-pinned-source-cases-") as temporary:
    root=Path(temporary)
    for repeat in range(3):
        for patched in (False,True):
            cold_parallel(root/f"cold-{repeat}-{patched}",patched,repeat+1)
    for patched in (False,True):
        cold_parallel(root/f"release-pair-{patched}",patched,"release.prepare vs portable.resolve",release_first=True)
    rejection_and_retry(root/"retry")
    env,desktop,sha=setup(root/"unit",True)
    r=subprocess.run([PY,"-m","unittest","-v","test_release_source_resolution"],env=env,cwd=desktop/"scripts",text=True,capture_output=True)
    assert r.returncode==0,r
    print(r.stderr.strip())
    env,desktop,sha=setup(root/"replay",False)
    for flags in ([],["--reverse"]):
        check([REAL_GIT,"apply","--whitespace=error",*flags,str(p)],desktop,env)
        assert (desktop/"scripts/sources.py").read_text()==(OLD if flags else NEW)
print("DESKTOP_MANAGED_SOURCE_PREPARATION=8 concurrent runs (two include release.prepare) + 3 failure/retry/dirty + 4 existing source tests + strict apply/reverse")

