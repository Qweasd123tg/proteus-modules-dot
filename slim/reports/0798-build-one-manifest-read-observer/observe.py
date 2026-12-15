from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
import hashlib,json,os,re,sys,unittest

ROOT = Path(sys.argv[1]).resolve()
mode = sys.argv[2]
sys.path.insert(0,str(ROOT/"scripts"))
_TMP = os.environ["TMPDIR"]
transient = re.compile(r"(?<=/)(tmp|portable-compatibility-|portable-serialization-|license-tests-|projection |Proteus\.next-|Proteus\.old-)([a-z0-9_]{6,16})(?=/|[\s'\"!:)\\]|$)")
tests = [
    "test_check_licenses.CheckLicensesTests.test_workspace_root_manifest_is_read_once",
    "test_portable_serialization.PortableSerializationTests.test_update_names_archive_from_validated_stage_without_reopening_provenance",
    *["test_release_portable_compatibility.PortableCompatibilityTests."+s for s in [
        "test_ready_record_checks_each_manifest_once_without_enforcing_compatibility",
        "test_desktop_preflight_and_postbuild_each_read_one_compatibility_snapshot",
        "test_full_release_manifest_and_runtime_preflight_use_one_read_each",
        "test_reuse_checks_each_staged_extension_manifest_once",
        "test_each_compatibility_gate_reads_its_extension_manifests_once",
        "test_desktop_update_reads_retained_base_extension_manifest_once",
        "test_extensions_only_requires_desktop_protocol_before_bundling",
    ]],
    "test_release_runtime_paths.ReadyTests.test_ready_preflight_reuses_each_manifest_and_keeps_feature_precedence",
    "test_release_vendor.VendorHarnessTests.test_batch_projection_reads_host_once_and_next_invocation_refreshes_it",
]
if mode in ("license", "serialization", "runtime"):
    tests=[tests[{"license":0,"serialization":1,"runtime":9}[mode]]]
elif mode != "normal":
    raise ValueError(mode)
raw = {}
orig_run=unittest.TestCase.run

def run(case,result=None):
    events=[]
    ids={}
    fired=False
    def normalize(value):
        value=value.replace(str(ROOT),"<tree>").replace(_TMP,"<tmp>")
        def tag(m):
            t=m.group(0)
            if t not in ids:
                ids[t]=m[1]+"<fixture"+str(len(ids))+">"
            return ids[t]
        return transient.sub(tag,value)
    def wrap(label,original):
        def observe(path,*a,**kw):
            nonlocal fired
            shown=normalize(str(path))
            extras={"license":"Cargo.toml","serialization":"release-sources.json","runtime":"extension.json"}
            if mode in extras and not fired and label=="text" and path.name==extras[mode]:
                fired=True
                path.read_text(*a,**kw)
            result=[label,shown,a,kw]
            events.append(result)
            try:
                value=original(path,*a,**kw)
            except (OSError,UnicodeError) as e:
                result.append([type(e).__name__,normalize(str(e))])
                raise
            try:
                normalized=normalize(value.decode() if isinstance(value,bytes) else value).encode()
            except UnicodeDecodeError:
                normalized=value
            result.append([len(normalized),hashlib.sha256(normalized).hexdigest()])
            return value
        return observe
    with ExitStack() as stack:
        for label in ("text","bytes"):
            method="read_"+label
            stack.enter_context(patch.object(Path,method,wrap(label,getattr(Path,method))))
        returned=orig_run(case,result)
    assert getattr(Path,"read_text") is baseline_text and getattr(Path,"read_bytes") is baseline_bytes
    raw[case.id()]=events
    if mode!="normal":
        assert fired
    return returned

baseline_text,baseline_bytes=Path.read_text,Path.read_bytes
suite=unittest.defaultTestLoader.loadTestsFromNames(tests)
assert suite.countTestCases()==len(tests)
with patch.object(unittest.TestCase,"run",run):
    result=unittest.TextTestRunner(verbosity=2).run(suite)
if mode=="normal":
    assert result.wasSuccessful() and result.testsRun==len(tests)==11
    assert set(raw)==set(tests)
    assert all(len(events)>0 for events in raw.values())
    data=json.dumps(raw,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()
    out=Path(os.environ["ARCH168_TRACE"])
    out.write_bytes(data)
    print(json.dumps({"cases":len(raw),"reads":sum(map(len,raw.values())),
                      "trace_sha256":hashlib.sha256(data).hexdigest()},sort_keys=True))
else:
    assert not result.errors and len(result.failures)==1 and not result.wasSuccessful()
    text=result.failures[0][1]
    assert "AssertionError" in text, text
    print("duplicate read caught by unchanged assertion",mode)
