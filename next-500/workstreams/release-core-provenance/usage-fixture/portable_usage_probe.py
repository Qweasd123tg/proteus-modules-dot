#!/usr/bin/env python3
"""Supplemental headless usage gate on an ORIGINALLY packaged, independently extracted copy.
Imports current release smoke helper read-only, but does not alter its checks or report.
"""
import argparse
import json
import os
from pathlib import Path
import sys
import tempfile
import urllib.parse
import uuid

EXPECTED = {"weighted": (200, 140), "unequal": (150, 115), "missing": (200, None), "zero": (200, 0)}
ENV_FIELDS = ("HOME", "PROTEUS_HOME", "XDG_DATA_HOME")


def report_rows(request, session):
    query = "?" + urllib.parse.urlencode({"session_dir": session})
    rows = request("/history" + query)
    assert isinstance(rows, list) and rows
    page = request("/history/page" + query + "&limit=100")
    assert page["start"] == 0 and page["total"] == len(rows) and page["messages"] == rows, page
    return rows


def require_metric(rows, case, *, old_core):
    marker = "PROTEUS_RELEASE_USAGE_" + case.upper()
    assert rows[-1]["role"] == "assistant" and not rows[-1]["streaming"]
    assert rows[-1]["text"] == "Fixture final: " + marker, rows[-1]
    assert all("turn_metrics" not in row for row in rows[:-1]), rows
    metrics = rows[-1]["turn_metrics"]
    assert metrics["models"] == [{"provider": "fake", "model": "fixture-usage"}], metrics
    assert type(metrics.get("output_tokens")) is int and metrics["output_tokens"] == 34, metrics
    expected_input, expected_cached = (None, None) if old_core else EXPECTED[case]
    for key, value in {"input_tokens": expected_input, "cached_input_tokens": expected_cached}.items():
        if value is None:
            assert key not in metrics, metrics
        else:
            assert type(metrics.get(key)) is int and metrics[key] == value, metrics
    return metrics


def overlay(config, packaged_profile, env):
    render = json.dumps
    text = f"""include = {render(str(packaged_profile))}
active_provider = "fake"
[providers.fake]
provider = "fake"
model = "fixture-usage"
stream = false
[agent_control]
surface = "none"
roles = []
[components.release-usage-fixture]
command = {render(str(Path(sys.executable).resolve()))}
args = ["-B", {render(str(Path(__file__).with_name("usage_model.py").resolve()))}]
env_allowlist = []
[components.release-usage-fixture.exports.model.fake]
[module_config.model.fake]
implementation = "fake"
"""
    # Same isolated HOME/runtime data wiring as the default relocated smoke.
    # Deliberately leave inherited sandbox mode, paths and network unchanged.
    for name in ("reference-model", "skill-pack", "memory-pack", "file-tools",
                 "git-tools", "shell-tool", "plan-tool", "rust-lsp", "policy-pack", "codex-patch"):
        text += f"\n[components.{name}]\nenv_allowlist = []\n[components.{name}.env]\n"
        text += "".join(f"{key} = {render(env[key])}\n" for key in ENV_FIELDS)
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text(text, encoding="utf-8")


def probe(bundle, scratch, smoke, *, old_core):
    profile = bundle / "share/configs/fixtures/restricted.toml"
    assert profile.is_file(), profile
    with tempfile.TemporaryDirectory(prefix="proteus-usage-fixture-", dir=scratch) as workdir:
        work = Path(workdir)
        # Whitelist rather than inherit: no service credentials, auth files, or proxy routing.
        env = {
            "PATH": str(bundle / "bin") + os.pathsep + "/usr/local/bin:/usr/bin:/bin",
            "HOME": str(work / "home"), "PROTEUS_HOME": str(work / "runtime"),
            "PROTEUS_CONFIG_HOME": str(work / "config"), "XDG_CONFIG_HOME": str(work / "xdg-config"),
            "XDG_DATA_HOME": str(work / "xdg-data"), "XDG_CACHE_HOME": str(work / "xdg-cache"),
            "XDG_STATE_HOME": str(work / "xdg-state"), "NO_PROXY": "localhost,127.0.0.1,::1",
        }
        Path(env["HOME"]).mkdir()
        workspace = work / "workspace"
        workspace.mkdir()
        (workspace / ".git").mkdir()
        (workspace / "AGENTS.md").write_text("SYNTHETIC_RELEASE_INSTRUCTIONS\n", encoding="utf-8")
        config = work / "config/configs/fixtures/release-usage.toml"
        overlay(config, profile, env)
        cli = [bundle / "bin/proteus", "--config", config, "--cwd", workspace, "--new-session"]
        first = {}
        receipt = {}
        with smoke.relocated_http(cli, workspace, env, work / "usage-live.log") as request:
            for case in EXPECTED:
                (workspace / f"usage-{case}.txt").write_text("PROTEUS_RELEASE_USAGE_" + case.upper() + "\n", encoding="utf-8")
                opened = request("/new-session", {"id": str(uuid.uuid4())})
                assert opened["ok"], opened
                session = opened["output"]["session_dir"]
                assert session not in {row[0] for row in first.values()}
                sent = request("/send", {"id": str(uuid.uuid4()), "session_dir": session,
                                         "text": f"read_file usage-{case}.txt"})
                assert sent["ok"], sent
                rows = report_rows(request, session)
                receipt[case] = require_metric(rows, case, old_core=old_core)
                journal = smoke.conversation_records(Path(session))
                assert journal, session
                first[case] = (session, rows, journal)
        with smoke.relocated_http(cli, workspace, env, work / "usage-cold.log") as request:
            for case, (session, live, journal) in first.items():
                resumed = request("/resume", {"id": str(uuid.uuid4()), "session_dir": session})
                assert resumed["ok"] and resumed["output"]["session_dir"] == session, resumed
                restored = report_rows(request, session)
                assert restored == live, (case, live, restored)
                assert require_metric(restored, case, old_core=old_core) == receipt[case]
                assert smoke.matches_journal(Path(session), journal, appended=False)
        return receipt


def main():
    if not __debug__:
        raise SystemExit("Use Python without -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", required=True, type=Path, help="Path to an already extracted Proteus")
    parser.add_argument("--desktop-source", required=True, type=Path, help="Exact checkout containing release smoke helper")
    parser.add_argument("--scratch", required=True, type=Path, help="Local writable temporary directory")
    parser.add_argument("--old-core", action="store_true", help="Expect no input/cache fields: negative control only")
    opts = parser.parse_args()
    sys.path.insert(0, str(opts.desktop_source.resolve() / "scripts"))
    import smoke_portable
    bundle = opts.bundle.resolve(strict=True)
    package_record = json.loads((bundle / "share/release-sources.json").read_text())
    receipt = probe(bundle, opts.scratch.resolve(strict=True), smoke_portable, old_core=opts.old_core)
    print(json.dumps({"checks": receipt, "sources": package_record["sources"],
                      "scope": "temporary process fixture, stock workflow/core, no real provider or UI"}, indent=2))


if __name__ == "__main__":
    main()
