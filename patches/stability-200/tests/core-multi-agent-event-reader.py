import json, os, pathlib, sys, tempfile, types
before, after, support = map(lambda v:pathlib.Path(v).resolve(),sys.argv[1:])
sys.path.insert(0,str(support))
with tempfile.TemporaryDirectory() as t:
    root = pathlib.Path(t)
    for version, path in [('old',before),('fixed',after)]:
        for mode, tail in [('clean',''),('bad-json','{broken}\n'),('bad-shape','{}\n')]:
            if mode=='bad-shape' and version=='old':
                continue
            ns = dict(__file__=str(support/"run.py"))
            exec(compile(path.read_bytes(),str(path),'exec'),ns)
            ns['runtime_observations']=lambda *args: ([],{'model_calls':2})
            ns['verified_journals']=lambda *args: {}
            output=root/f'{version}-{mode}'
            driver=root/f'driver-{version}-{mode}'
            driver.write_text('#!/usr/bin/env python3\nimport time\ntime.sleep(.15)\nprint(\'{"phase":"done","elapsed_ms":150}\',flush=True)\nprint('+repr(tail)+',end="",flush=True)\n')
            driver.chmod(0o755)
            args=types.SimpleNamespace(output=output, module=root/'module', delay_ms=0, storage=None, idle_cap=None, binary=root/'core', rounds=1, driver=driver, payload_kib=1, timeout=4, interval=.02, max_pss_mib=4096)
            try:
                r=ns['measure'](args,1,0)
            except RuntimeError as e:
                assert version=='fixed' and mode!='clean' and 'event reader failed' in str(e), (version, mode,e)
                assert isinstance(e.__cause__,ValueError)
            else:
                assert mode=='clean' or version=='old', (version,mode,r)
                assert r['status']=='passed'
            work=output/'peers-1-repeat-0'
            assert (work/'samples.json').exists()
            assert (work/'events.jsonl').read_text().endswith(tail)
            assert (work/'report.json').exists() == (mode=='clean' or version=='old')
print("clean paired real subprocess, old falsely passes a broken event after done; fixed rejects bad JSON and malformed phase")
