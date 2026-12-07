#!/usr/bin/env python3
"""Compare the pinned eight-file Desktop fixture before / after, without building."""
import argparse
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch

COMMON = {
    "_fixture_source.py": "ec46f1e7ab960d258e86905aca5b8e0e64874e89",
    "component_names.py": "467afe1c0515d553b0dd5530b50dccfa916a712e",
    "release_metadata.py": "8093fcf9589ee602203617f14b89407a33a273d6",
    "release_symbols.py": "fb806b6ded888277d34b91cf271103ebfa46d12c",
    "runtime_paths.py": "7ceaf57fb047a7c92fea0ebe3fa5f345227b9b0d",
}
VARIANT = {
    "upstream": ("36c6f21a7f98232b5fbc3c75fac524b08ada8128", "8a3235113447580dc835a989e5388b426fb7d868", "a55480cf04fc654b146d15d44acdc4f6bc7def15"),
    "combined": ("5dd03ce593f8a0a020fc8467348baf9d30f13487", "2dfc4f4611a10d36a4d6cc68683a95b02666e608", "b50a851722c90e60309155be3074096c329b3f97"),
}
def guard(event, args):
    if event == "open" and args[2] & (os.O_CREAT | os.O_TRUNC | os.O_APPEND | os.O_WRONLY | os.O_RDWR):
        raise RuntimeError("filesystem write blocked")
    if event in {"os.mkdir", "os.remove", "os.rename", "os.rmdir", "os.link", "os.symlink", "os.chmod", "os.chown", "os.utime", "os.truncate", "os.system", "os.fork", "os.exec", "os.posix_spawn", "subprocess.Popen"} or event.startswith("socket."):
        raise RuntimeError(f"unexpected effect blocked: {event}")
def need(value, message):
    if not value:
        raise ValueError(message)
def main():
    args = argparse.ArgumentParser()
    args.add_argument("variant", choices=VARIANT)
    args.add_argument("fixture", type=Path)
    a = args.parse_args()
    root = a.fixture.resolve()
    sys.dont_write_bytecode = True
    sys.addaudithook(guard)
    scripts = root / "scripts"
    need(not (scripts / "__pycache__").exists(), "run from a fixture without .pyc")
    blobs = COMMON | dict(zip(("portable.py", "portable_state.py", "test_release_portable_compatibility.py"), VARIANT[a.variant]))
    for name, expected in blobs.items():
        content = (scripts / name).read_bytes()
        need(hashlib.sha1(f"blob {len(content)}\0".encode() + content).hexdigest() == expected, f"unexpected bytes: {name}")
    sys.path.insert(0, str(scripts))
    import test_release_portable_compatibility as fixture
    p, state, _ = fixture.load_portable()
    combined = a.variant == "combined"
    need(tuple(state.COMPONENTS) == ("desktop", "core", "modules", "extensions"), "component order")
    primary = p.PORTABLE
    need(primary == root / "build" / "Proteus", "ordinary destination")
    supplied = root / "different-input"
    detected = primary.with_name("Proteus-Forge")
    options = p.parser()
    need(("--verify-retained" in options.format_help()) == combined, "verify option presence")
    original = p._update
    observed = []
    def observe(args, selected, dest):
        observed.append((args.forge, getattr(args, "verify_retained", None), tuple(selected), dest))
        return original(args, selected, dest)
    guarded = {k: fixture.forbidden for k in ("update_lock", "read_record", "assemble", "publish", "archive", "resolve", "limit", "build_binary", "prepare_desktop", "copy_tracked", "assemble_modules", "verify_extension_source")}
    if combined:
        guarded["_verify_retained"] = fixture.forbidden
    results = []
    with patch.multiple(p, **guarded, _update=observe):
        # Forge enabled by env only, CLI only, both, or neither. Compare default vs explicit input.
        for env in (None, "", "no-such-forge"):
            for cli in (False, True):
                for custom_base in (False, True):
                    for verify in ((False, True) if combined else (False,)):
                        forge = cli or bool(env)
                        dest = detected if forge else primary
                        base = supplied if custom_base else dest
                        flags = ["--components", "core", "--plan"]
                        if cli: flags.append("--forge")
                        if verify: flags.append("--verify-retained")
                        if custom_base: flags += ["--base", str(supplied)]
                        environment = {} if env is None else {"PROTEUS_FORGE_BINARY": env}
                        out, err = io.StringIO(), io.StringIO()
                        with patch.dict(os.environ, environment, clear=True), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                            rv = p.main(flags)
                        need(rv is None and not err.getvalue(), "unexpected plan result")
                        need(observed.pop() == (forge, verify if combined else None, ("core",), dest), "selection/flags/destination")
                        expected = [f"Base: {base}"] + ([f"Forge portable: {dest}"] if forge else []) + ["desktop: reuse ready base", "core: build", "modules: reuse ready base", "extensions: reuse ready base"]
                        need(out.getvalue().splitlines() == expected, "unexpected plan or extra output")
                        results.append({"env": env, "forge_flag": cli, "explicit_base": custom_base, "verify": verify, "target": dest.name, "input": base.name})
    print(json.dumps({"variant": a.variant, "passed": len(results), "only_build": "core", "unexpected_effects": 0, "cases": results}, indent=2))
if __name__ == "__main__":
    main()
