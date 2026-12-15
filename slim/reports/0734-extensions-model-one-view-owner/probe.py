"""Account one view map against two and check differential coverage.

Pass the before/after full-stack source directories, the exact built SDK rlib,
and its Cargo target. Uses one scratch tree per probe, no remote writes.
"""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent


def arguments():
    ap = argparse.ArgumentParser()
    ap.add_argument("before", type=Path, help="unmodified packages/model/src")
    ap.add_argument("after", type=Path, help="edited packages/model/src")
    ap.add_argument("sdk", type=lambda p: Path(p).resolve(), help="exact compiled non-http SDK rlib")
    ap.add_argument("target", type=Path, help="its Cargo target directory")
    return ap.parse_args()


def source_variant(source, temporary, edit):
    for path in source.glob("*.rs"):
        temporary.joinpath(path.name).write_text(path.read_text(), encoding="utf-8")
    for file, old, new in edit:
        path = temporary / file
        text = path.read_text(encoding="utf-8")
        assert text.count(old) == 1, (file, old)
        path.write_text(text.replace(old, new), encoding="utf-8")


def compile_it(args, source, temp, flags, edits=()):
    source_variant(source, temp, edits)
    output = temp / "model"
    dependency_dirs = sorted({file.parent for p in ("*.rlib", "*.rmeta", "*.so")
                              for file in args.target.rglob(p)})
    command = [os.environ.get("RUSTC", "rustc"), "--edition=2024", "--crate-name=model",
               "-Cdebuginfo=0", "-Cstrip=debuginfo",
               "--extern", f"proteus_extension={args.sdk}",
               *[flag for path in dependency_dirs for flag in ("-L", f"dependency={path}")],
               *flags, "-o", str(output), str(temp / "main.rs")]
    subprocess.run(command, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return output


def mutations():
    yield (
        'erase-attempt-on-non-picker-rebind', 'main.rs',
        '            self.update_view(view, ModelView::clear_navigation);\n            if surface',
        '            self.views.remove(view);\n            if surface',
        'reject-once',
    )
    yield (
        'share-attempt-with-unrelated-view', 'main.rs',
        '.get(view)\n            .and_then(|state| state.fallback_attempt.as_deref());',
        '.values()\n            .find_map(|state| state.fallback_attempt.as_deref());',
        'second-badge',
    )
    yield (
        'leave-child-open-in-another-surface', 'preview.rs',
        '        self.models_open = false;\n        self.preview = None;',
        '        self.preview = None;',
        'reset-child-without-closing',
    )
    yield (
        'keep-attempt-after-close-callback', 'main.rs',
        '        self.views.remove(view);\n    }\n\n    fn action',
        '        self.update_view(view, ModelView::clear_navigation);\n    }\n\n    fn action',
        'same-view-close-reopen',
    )
    yield (
        'compare-name-instead-of-provider-and-name', 'settings.rs',
        '    if previous.is_some_and(|(p, name)| model.matches(p, name)) {',
        '    if previous.is_some_and(|(_, name)| model.name == name) {',
        'other-window-tries-its-new-provider',
    )
    yield (
        'never-observe-explicit-readonly-ack', 'main.rs',
        '        if !writable && previous.is_none() {',
        '        if !writable {',
        'writable-again',
    )
    yield (
        'treat-null-control-as-confirmed-explicit', 'main.rs',
        '        if control.opt_str("value")? != settings::DEFAULT {',
        '        if control.opt_str("value").unwrap_or("") != settings::DEFAULT {',
        'input-absence-0',
    )


def main():
    args = arguments()
    with tempfile.TemporaryDirectory(prefix="model-owner-probe-") as temp:
        td = Path(temp)
        old = '#[cfg(test)]\nmod tests;'
        new = old + '\n#[cfg(test)]\n#[path = "cost.rs"]\nmod cost;'
        td.joinpath("cost.rs").write_bytes(HERE.joinpath("cost.rs").read_bytes())
        for name, source in [("before", args.before), ("after", args.after)]:
            flags = ["--test"] + (["--cfg=one_view"] if name == "after" else [])
            exe = compile_it(args, source, td, flags, [("main.rs", old, new)])
            print(name, flush=True)
            subprocess.run([exe, "cost::model_view_layout_accounting", "--exact",
                            "--test-threads=1", "--nocapture"], check=True)
        baseline = compile_it(args, args.after, td, [])
        trace = td / "baseline.trace"
        run = lambda output: subprocess.run(
            [sys.executable, "-B", str(HERE / "wire.py"), baseline, output],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
        assert run(trace).returncode == 0
        for name, file, old, new, phase in mutations():
            compile_it(args, args.after, td, [], [(file, old, new)])
            target = td / "mutated.trace"
            result = run(target)
            if result.returncode:
                # Mutation rejected by a wire invariant, not by compilation or crash.
                assert f"AssertionError: fixture phase {phase}".encode() in result.stderr, result.stderr
                print(f"caught {name} in {phase} assertion", flush=True)
            else:
                lhs, rhs = trace.read_bytes().splitlines(), target.read_bytes().splitlines()
                assert lhs != rhs, name
                offset = next((i for i, (a, b) in enumerate(zip(lhs, rhs)) if a != b), min(len(lhs), len(rhs)))
                phase = next((x for x in reversed(lhs[:offset + 1]) if b"fixture_phase" in x), b"(first)")
                print(f"caught {name} first diff after {phase.decode()}", flush=True)


if __name__ == "__main__":
    main()
