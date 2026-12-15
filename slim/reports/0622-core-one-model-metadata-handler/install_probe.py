from pathlib import Path
import shutil, sys
d=Path(sys.argv[1])/'crates/proteus-core/tests'
shutil.copyfile('probe.rs',d/'arch138_metadata.rs')
s=(d/'fixtures/process_model.py').read_text()
needle='    if method in config.get("metadata_errors", {}):'
new='''    if method in ("catalog", "quota", "estimate_input"):
        marker = Path(config["probe_marker"])
        with Path(config["probe_wire"]).open("a") as f:
            f.write(json.dumps([method, params], sort_keys=True, ensure_ascii=False) + "\\n")
        if config.get("probe_wait"):
            context.on_cancel(lambda: marker.write_text("canceled"))
            marker.write_text("started")
            until = time.monotonic() + config["probe_wait"]
            while not context.is_cancelled() and time.monotonic() < until:
                time.sleep(0.01)
            context.ensure_active()
'''
assert s.count(needle)==1
(d/'fixtures/arch138.py').write_text(s.replace(needle,new+needle))
