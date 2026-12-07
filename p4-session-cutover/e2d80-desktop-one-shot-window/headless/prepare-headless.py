#!/usr/bin/env python3
"""Prepare an isolated, no-GPUI probe. No builds, dependency fetches or socket use."""
import argparse
from pathlib import Path
import shutil
import subprocess
import tomllib

DESKTOP = "abde6bcbc3b0ddb5d4cf160bb256d88ccd18db10"
CORE = "52222101f566875c8ca102a522130fa172d3bede"
LOCK_BLOB = "02c7e8be2742d150937bb5085af793875871615c"

def git(repo, *argv):
    return subprocess.check_output(["git", "-C", str(repo), *argv]).decode().strip()

def block(src, start, end):
    start_at = src.index(start)
    return src[start_at:src.index(end, start_at + len(start))]

def packages(data):
    return { (p["name"],p["version"],p.get("source"),p.get("checksum")) for p in data["package"] }

def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("desktop", type=Path, help="pinned Desktop checkout with E72+E78+E79+E80")
    cli.add_argument("probe", type=Path, help="must be a new checkout-independent directory")
    cli.add_argument("--check-lock", action="store_true",
        help="read-only check of already resolved isolated lock")
    args = cli.parse_args()
    repo, dst = args.desktop.resolve(), args.probe.resolve()
    if git(repo, "rev-parse", "HEAD") != DESKTOP:
        cli.error("Desktop HEAD is not pinned abde6bcb; use a detached scratch worktree")
    if git(repo, "hash-object", str(repo/"Cargo.lock")) != LOCK_BLOB:
        cli.error("Desktop Cargo.lock differs from the exact commit")
    source_blob_manifest = {
        "src/api/mod.rs": "b6c19c7bdb02e078f69d3539f3db1399ed4d5f57",
        "src/api/exact_text_once/loopback.rs": "7eabaa09c3acfc455162e1a48f5adfb8fdbd277d",
        "src/conversations.rs": "5a87e75d7d42b23d72c60402d4bb90abf99b64d9",
        "src/backend.rs": "73f5d1b949dbbdfe8c276c982e7c74a6be68a49b",
        "src/api/exact_resume.rs": "d8b2331009fc324d64278650b4f8d52f364be296",
        "src/api/exact_text_once.rs": "9e02554d05a9a5cb50090968627c92c7049c7bd6",
        "src/api/exact_body.rs": "63e3af6a7927741242b5c598a7f3ea3a6310df7d",
        "src/api/proxy.rs": "624c78a972ea48ca36c03d84476b9da73abed135",
        "src/api/transport.rs": "1c6a5d9941e93b52213b6e7450acaf14bf76df70",
        "crates/client-common/src/lib.rs": "d7bd3c14208d0eb8935bad76bc34c8fa385ba286",
        "src/startup_trace.rs": "5ce4a14e28e306df898ed5b968274e8a07553431",
    }
    for p, known in source_blob_manifest.items():
        if git(repo, "hash-object", str(repo/p)) != known:
            cli.error(f"unexpected source blob: {p}")
    desktop_lock = tomllib.loads((repo/"Cargo.lock").read_text())
    if args.check_lock:
        probe_lock = tomllib.loads((dst/"Cargo.lock").read_text())
        entries = packages(probe_lock)
        if not any(n == "proteus-desktop-headless" for n, *_ in entries):
            cli.error("probe lock has not been resolved")
        extra = sorted(p for p in entries if p[0] != "proteus-desktop-headless" and p not in packages(desktop_lock))
        if extra:
            cli.error(f"probe dependency changed vs Desktop lock: {extra}")
        print("Probe lock subset of exact Desktop lock; feature graph remains reduced.")
        return
    if dst == repo or repo in dst.parents:
        cli.error("probe must not be inside the Desktop checkout")
    full_api = (repo/"src/api/mod.rs").read_text()
    api = block(full_api, "/// Blocking HTTP client", "    pub fn bootstrap(") + "}\n"
    conv = (repo/"src/conversations.rs").read_text()
    selection = block(conv, "#[derive(Clone, Debug, Serialize, Deserialize)]\n#[serde(deny_unknown_fields)]\npub(crate) struct SavedProteusSelection", "\n}\n") + "\n}\n"
    common = (repo/"crates/client-common/src/lib.rs").read_text()
    normalize = block(common, "pub fn normalize_local_origin(", "\n#[cfg(test)]")
    backend = (repo/"src/backend.rs").read_text()
    timeout = next(l for l in backend.splitlines() if l.startswith("pub(crate) const READY_TIMEOUT:"))
    direct = {}
    for name in ["anyhow", "serde", "serde_json", "ureq", "url", "uuid"]:
        versions = {p["version"] for p in desktop_lock["package"] if p["name"] == name}
        if len(versions) != 1:
            cli.error(f"expected one locked {name} version, got {versions}")
        direct[name] = versions.pop()
    dst.mkdir(mode=0o700, exist_ok=False)
    io = dst/"src/api/exact_text_once"
    io.mkdir(parents=True, exist_ok=False)
    (dst/"Cargo.toml").write_text(f'''[package]
name = "proteus-desktop-headless"
version = "0.0.0"
edition = "2024"

[dependencies]
anyhow = "={direct["anyhow"]}"
serde = {{ version = "={direct["serde"]}", features = ["derive"] }}
serde_json = "={direct["serde_json"]}"
ureq = {{ version = "={direct["ureq"]}", default-features = false, features = ["json"] }}
url = "={direct["url"]}"
uuid = {{ version = "={direct["uuid"]}", features = ["v4", "serde"] }}
proteus-contracts = {{ git = "https://github.com/Proteus-harness/Proteus-core.git", rev = "{CORE}" }}

[profile.dev]
debug = 0
incremental = false
''')
    shutil.copyfile(repo/"Cargo.lock", dst/"Cargo.lock")
    (dst/"src/lib.rs").write_text(f'''#![allow(dead_code, unused_imports)]
extern crate self as proteus_client_common;
use std::net::IpAddr;
use url::{{Host, Url}};
{normalize}
mod startup_trace;
mod backend {{
use std::time::Duration;
{timeout}
}}
mod conversations {{
use std::path::PathBuf;
use serde::{{Deserialize, Serialize}};
{selection}
}}
mod api;
''')
    (dst/"src/api/mod.rs").write_text('''use std::{collections::HashSet, path::PathBuf, sync::{Arc, Mutex}};
mod exact_body;
mod exact_resume;
mod exact_text_once;
mod proxy;
mod transport;
pub(crate) use exact_resume::ExactResumeAck;
pub(crate) use exact_text_once::ExactTextOnceOutcome;
''' + api + "\n" + block(full_api, "fn request_id(kind:", "\n/// Server-sent"))
    for rel in ["src/api/exact_resume.rs", "src/api/exact_body.rs", "src/api/exact_text_once.rs", "src/api/exact_text_once/loopback.rs", "src/startup_trace.rs"]:
        shutil.copyfile(repo/rel, dst/rel)
    # The omitted tests require unrelated Bootstrap/SSE methods. Production files
    # are otherwise used verbatim, including loopback recognition and IdleTransport.
    for rel in ["src/api/proxy.rs", "src/api/transport.rs"]:
        content = (repo/rel).read_text().split("\n#[cfg(test)]", 1)[0]
        (dst/rel).write_text(content.rstrip() + "\n")
    print(f"Prepared only: {dst}. No build or test run.")

if __name__ == "__main__":
    main()
