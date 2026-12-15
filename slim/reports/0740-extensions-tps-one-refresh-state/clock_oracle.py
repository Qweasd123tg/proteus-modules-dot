"""Compile the actual timer decision bodies with a frozen monotonic clock.

Only the small phase oracle substitutes Instant::now. The wire test uses the
unmodified worker binaries and their real production polling intervals.
"""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile


def block(text, signature):
    start = text.index(signature)
    first = text.index("{", start)
    depth = 0
    for index in range(first, len(text)):
        byte = text[index]
        depth += (byte == "{") - (byte == "}")
        if depth == 0:
            return text[start:index + 1]
    raise ValueError(signature)


def due(text, typ, start):
    pos = text.index("let due =", start)
    expr = text[pos + len("let due ="):text.index(";", pos)].strip()
    return f"impl {typ} {{ fn due(&self) -> bool {{ {expr} }} }}"


HEADER = """
use std::{sync::LazyLock, time::{Duration, Instant}};
static NOW: LazyLock<Instant> = LazyLock::new(Instant::now);
fn clock() -> Instant { *NOW }
"""

MATRIX = """
fn main() {
    let mut checks = 0;
    for visible in [false, true] {
        for running in [false, true] {
            let a = Old { deadline: None, usage_retries: 8, running, sampling_visible: visible };
            let b = New { refresh: Refresh::Requested, running, sampling_visible: visible };
            assert_eq!((a.due(), a.poll()), (b.due(), b.poll()), "fresh");
            assert_eq!(b.refresh.retries(), 8, "fresh budget");
            checks += 1;
            for retries in 0..=7 {
                for ns in [-2_000_000_000i64, -50_000_000, -1, 0, 1, 999_999,
                           49_999_999, 50_000_000, 50_000_001, 1_999_999_999,
                           2_000_000_000, 2_000_000_001] {
                    let offset = Duration::from_nanos(ns.unsigned_abs());
                    let until = if ns < 0 { clock() - offset } else { clock() + offset };
                    let a = Old { deadline: Some(until), usage_retries: retries, running,
                                  sampling_visible: visible };
                    let b = New { refresh: Refresh::Waiting { until, retries }, running,
                                  sampling_visible: visible };
                    assert_eq!((a.due(), a.poll()), (b.due(), b.poll()), "wait {ns}, {retries}, {visible}, {running}");
                    assert_eq!(b.refresh.retries(), retries, "existing budget");
                    checks += 1;
                }
            }
        }
    }
    println!("{} timer comparisons", checks);
}
"""


def assemble(before, after):
    constants = [line for line in after.splitlines() if line.startswith((
        "const POLL:", "const CACHED_USAGE_RETRIES:"))]
    assert len(constants) == 2
    src = HEADER + "\n".join(constants)
    src += """
struct Old { deadline: Option<Instant>, usage_retries: u8, running: bool, sampling_visible: bool }
struct New { refresh: Refresh, running: bool, sampling_visible: bool }
#[derive(Clone, Copy)]
"""
    src += block(after, "enum Refresh ")
    src += "\n" + block(after, "impl Refresh ")
    src += "\nimpl Old {\n" + block(before, "fn poll(&self)") + "\n" + block(
        before, "fn needs_periodic_sample(&self)") + "\n}"
    src += "\nimpl New {\n" + block(after, "fn poll(&self)") + "\n}"
    src += due(before, "Old", before.index("fn render("))
    src += due(after, "New", after.index("fn render("))
    return src.replace("Instant::now()", "clock()") + MATRIX


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("before", type=Path, help="baseline TPS src/main.rs")
    ap.add_argument("after", type=Path, help="candidate TPS src/main.rs")
    args = ap.parse_args()
    exact = assemble(args.before.read_text(), args.after.read_text())
    mutations = [
        ("no-live-without-retries", "running || retries > 0", "running && retries > 0"),
        ("lose-last-retry", "running || retries > 0", "running || retries > 1"),
        ("shorten-fresh-budget", "Self::Requested => CACHED_USAGE_RETRIES",
         "Self::Requested => CACHED_USAGE_RETRIES - 1"),
        ("replace-exact-expiry-with-ms-rounded", ".is_some_and(|delay| delay.is_zero())",
         ".is_some_and(|delay| delay.as_millis() == 0)"),
        ("poll-too-fast-after-due", "delay.max(Duration::from_millis(50))",
         "delay.max(Duration::from_millis(20))"),
        ("delay-the-first-explicit-read", "Self::Requested => Some(Duration::ZERO)",
         "Self::Requested => Some(POLL)"),
    ]
    with tempfile.TemporaryDirectory(prefix="tps-clock-oracle-") as tmp:
        src, exe = Path(tmp)/"clock.rs", Path(tmp)/"clock"
        for name, old, new in [("exact", None, None), *mutations]:
            text = exact
            if old:
                assert text.count(old) == 1, (name, old)
                text = text.replace(old, new)
            src.write_text(text)
            subprocess.run([os.environ.get("RUSTC", "rustc"), "--edition=2024",
                            "-Cstrip=debuginfo", str(src), "-o", str(exe)], check=True)
            result = subprocess.run([exe], capture_output=True, text=True)
            if old:
                assert result.returncode != 0 and "assertion" in result.stderr, name
                print(f"caught {name}")
            else:
                assert result.returncode == 0, result.stderr
                print(result.stdout.strip())


if __name__ == "__main__":
    main()
