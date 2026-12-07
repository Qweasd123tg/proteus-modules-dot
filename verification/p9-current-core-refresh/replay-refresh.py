#!/usr/bin/env python3
"""Offline reconciliation of a pinned Core source tree and architecture stack."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

BASE = "b657bfd7cbf9f11ad3853893392ffa1afe95f492"
CURRENT_COMMIT = "058bf7ffea5f9e2a661028f47318dd9da84c7d3b"
CURRENT_TREE = "8b368eaf93f840744e3a3bc524c5cd3decacd1a1"
STACK = "df224f14a01ac24aaa480e3d6ebd897963753366"
FINAL = "2b89b058b81b57f3bbe26a7d3899f36d4013c0f7"
PATCH_SHA = "155530d182f60e4a997b83e68df7610eb3e24421a87bc9c436e590725bb31d74"
MODEL = "crates/proteus-core/src/app_server/session_model/tests.rs"
SELECT = "crates/proteus-core/src/app_server/session_selection/tests.rs"
CONFLICT = [
    ("0163982c3b6f18182beca9ef0f2e35507c11a8f7", b"1"),
    ("849359c8d7ddb11f6d935dc325e7274c22bb0cad", b"2"),
    ("9629ea4465090d9971227873108a53551d0adf01", b"3"),
]
ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
ENV.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
           GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1",
           GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0", GIT_ALLOW_PROTOCOL="", LC_ALL="C")


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def call(*args, env=ENV, data=None, expected=0):
    p = subprocess.run(["git", *map(str, args)], env=env, input=data,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if p.returncode != expected:
        raise ValueError(f"git {args[0]} exited {p.returncode}: {p.stderr.decode(errors='replace').strip()}")
    return p.stdout


def reconcile(objects):
    """Core algorithm accepts only the three exact verified source object IDs."""
    need(":" not in str(objects) and Path(objects).is_dir(), "invalid Git object directory")
    with tempfile.TemporaryDirectory(prefix="proteus-core-refresh-") as temp:
        g = Path(temp) / "proof.git"
        call("init", "--bare", "--template=", "-q", g)
        env = ENV | {"GIT_DIR": str(g), "GIT_ALTERNATE_OBJECT_DIRECTORIES": str(objects)}

        def run(*cmd, data=None, expected=0):
            return call(*cmd, env=env, data=data, expected=expected)

        out = run("merge-tree", "--write-tree", f"--merge-base={BASE}", CURRENT_TREE, STACK, expected=1)
        first = out.splitlines()[0]
        entries = out.split(b"\n\n", 1)[0].splitlines()[1:]
        files = [b"100644 " + sha.encode() + b" " + stage + b"\t" + MODEL.encode()
                 for sha, stage in CONFLICT]
        need(entries == files, "unexpected merge conflict; stop and review")
        tmp = first.decode()
        run("read-tree", tmp)
        model = run("show", f"{tmp}:{MODEL}")
        pattern = rb"^<<<<<<< [^\n]+\n(.*?)^=======\n(.*?)^>>>>>>> [^\n]+\n\}\n"
        matches = list(re.finditer(pattern, model, re.M | re.S))
        need(len(matches) == 1, "unexpected model-test conflict")
        m = matches[0]
        need(b"new_chats_use_last_model_and_restore_each_providers_remembered_effort" in m[1]
             and b"async fn seed_saved_history" in m[2], "unexpected model-test branches")
        model = model[:m.start()] + m[1] + b"}\n\n" + m[2] + b"}\n" + model[m.end():]
        selection = run("show", f"{tmp}:{SELECT}")
        needle = (b'        model: ModelRef::new("fake", "saved-legacy-choice"),\n'
                  b'        reasoning: ReasoningConfig::new(Some("high".into()), false),\n')
        need(selection.count(needle) == 1, "legacy selection fixture differs")
        selection = selection.replace(needle, needle + b"        profile: None,\n")
        for path, data, wanted in (
            (MODEL, model, "26e0a304a41a9776825a01839e2c3cffd0e5b46c"),
            (SELECT, selection, "96f22387a0b4c5c0d4fdbc2bcd3d15dc3eab4616"),
        ):
            sha = run("hash-object", "-w", "--stdin", data=data).decode().strip()
            need(sha == wanted, f"unexpected resolved blob for {path}")
            run("update-index", "--cacheinfo", f"100644,{sha},{path}")
        need(run("write-tree").decode().strip() == FINAL, "unexpected final tree")
        run("diff", "--cached", "--check", CURRENT_TREE)
        patch = run("diff", "--cached", "--full-index", "--binary", CURRENT_TREE)
        need(hashlib.sha256(patch).hexdigest() == PATCH_SHA, "unexpected cumulative patch bytes")
        run("apply", "--cached", "--reverse", "--whitespace=error", "-", data=patch)
        need(run("write-tree").decode().strip() == CURRENT_TREE, "reverse did not restore current tree")
        run("apply", "--cached", "--whitespace=error", "-", data=patch)
        need(run("write-tree").decode().strip() == FINAL, "reapply changed result")
        return patch


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--core", type=Path, required=True,
                   help="local Core Git checkout holding the exact upstream commit and old assembled tree")
    a.add_argument("--output", type=Path, required=True,
                   help="new file for the verified patch; never overwritten")
    args = a.parse_args()
    p = args.core.resolve(strict=True)
    head_tree = call("-C", p, "rev-parse", "--verify", f"{CURRENT_COMMIT}^{{tree}}").decode().strip()
    need(head_tree == CURRENT_TREE, "upstream commit tree differs from the separately reconstructed tree")
    objects = call("-C", p, "rev-parse", "--path-format=absolute", "--git-path", "objects").decode().strip()
    patch = reconcile(objects)
    with args.output.open("xb") as f:
        f.write(patch)
    print(json.dumps({"base_commit": CURRENT_COMMIT, "base_tree": CURRENT_TREE,
                      "patched_tree": FINAL, "patch_sha256": PATCH_SHA,
                      "resolved_test_files": [MODEL, SELECT], "reverse_reapply_verified": True}))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as exc:
        raise SystemExit(f"REJECT: {exc}") from None
