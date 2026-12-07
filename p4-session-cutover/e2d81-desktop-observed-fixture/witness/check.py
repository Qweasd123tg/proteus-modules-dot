"""Run the exact E81 emitter through a strict collector, using only synthetic data."""
import argparse
import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PREFIX = b"PROTEUS_E81_OBSERVATION "
ENV = b"PROTEUS_E81_TRACE"
HERE = Path(__file__).resolve().parent
EMITTER = None
COLLECTOR = None


def import_collector(path):
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location("e81_actual_assemble", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def run(mode, env):
    with tempfile.TemporaryDirectory(prefix="proteus-e81-probe-") as cwd:
        (Path(cwd) / "e81-test-root").mkdir(mode=0o700)
        proc = subprocess.run(
            (str(EMITTER), mode), cwd=cwd, env={} if env is None else {ENV: env},
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            check=True, timeout=4,
        )
        if {p.name for p in Path(cwd).iterdir()} != {"e81-test-root"}:
            raise AssertionError("environment option unexpectedly created a trace path")
    if proc.stdout:
        raise AssertionError("test fixture unexpectedly used stdout")
    return proc.stderr


def payloads(stream):
    # Independently check the emitter wire before calling the production parser.
    rows = stream.splitlines(keepends=True)
    assert rows and all(r.startswith(PREFIX) and r.endswith(b"\n") for r in rows), (
        "malformed producer trace framing")
    return [json.loads(row[len(PREFIX):]) for row in rows]


def encode(events):
    return b"".join(PREFIX + json.dumps(e, separators=(",", ":")).encode() + b"\n"
                    for e in events)


class Interop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.valid = run("valid", b"1")
        cls.events = payloads(cls.valid)

    def rejected(self, malformed):
        with self.assertRaises(RuntimeError):
            COLLECTOR.parse_app(malformed)

    def test_native_valid_prefix_version_order_and_reader(self):
        self.assertEqual([e["kind"] for e in self.events],
                         ["trace_started", "spawn", "listener_ready", "close", "trace_finished"])
        self.assertTrue(all(e["version"] == 1 for e in self.events))
        times = [e["monotonic_ns"] for e in self.events]
        self.assertEqual(times, sorted(set(times)))
        self.assertEqual(len(COLLECTOR.parse_app(self.valid)), 5)
        with tempfile.TemporaryDirectory(prefix="proteus-e81-capture-") as cwd:
            capture = Path(cwd) / "trace.log"
            capture.write_bytes(self.valid)
            capture.chmod(0o600)
            self.assertEqual(COLLECTOR.read_app(capture), COLLECTOR.parse_app(self.valid))
            link = Path(cwd) / "alias.log"
            link.symlink_to(capture)
            with self.assertRaises(RuntimeError):
                COLLECTOR.read_app(link)
            capture.chmod(0o644)
            with self.assertRaises(RuntimeError):
                COLLECTOR.read_app(capture)

    def test_environment_must_match_exactly_and_is_not_a_destination(self):
        for value in (None, b"", b"0", b"01", b"true", b"1 ", b"1\n", b"relative-destination", b"\xff"):
            with self.subTest(value=value):
                self.assertEqual(run("valid", value), b"")
        self.assertTrue(run("valid", b"1").startswith(PREFIX))

    def test_emitter_failure_poison_is_terminal_and_not_evidence(self):
        expected = {"unknown-kind": 1, "line-cap": 1, "count-cap": 63}
        for mode, successful in expected.items():
            with self.subTest(mode=mode):
                wire = run(mode, b"1")
                events = payloads(wire)
                self.assertEqual([e["kind"] for e in events].count("trace_invalid"), 1)
                self.assertEqual(len(events) - 1, successful)
                self.assertEqual(events[-1]["kind"], "trace_invalid")
                self.assertEqual(set(events[-1]["payload"]), {"reason"})
                self.assertNotIn(b"external_kernel_evidence", wire)
                self.rejected(wire)

    def test_torn_duplicate_and_foreign_capture_are_not_spliced(self):
        frames = self.valid.splitlines(keepends=True)
        faults = {
            "missing-final-lf": self.valid[:-1],
            "torn-json": self.valid[:-5] + b"\n",
            "crlf": self.valid.replace(b"\n", b"\r\n", 1),
            "duplicate-frame": frames[0] + self.valid,
            "dropped-first": b"".join(frames[1:]),
            "unrelated-stderr": b"unrelated\n" + self.valid,
            "oversize-frame": PREFIX + b"x" * 4096 + b"\n",
            "oversize-capture": self.valid * (512 * 1024 // len(self.valid) + 1),
            "duplicate-envelope-key": self.valid.replace(b'{', b'{"kind":"spawn",', 1),
            "duplicate-payload-key": self.valid.replace(
                b'"helper_pid":81', b'"helper_pid":81,"helper_pid":82', 1),
        }
        for label, wire in faults.items():
            with self.subTest(label=label):
                self.assertNotEqual(wire, self.valid, "fault injection did not run")
                self.rejected(wire)
        fields = [
            ("sequence", True), ("sequence", self.events[0]["sequence"] + 4),
            ("version", 2), ("monotonic_ns", self.events[0]["monotonic_ns"]),
            ("kind", "kernel_reap"), ("unexpected", 1),
        ]
        for key, value in fields:
            with self.subTest(key=key, value=value):
                other = copy.deepcopy(self.events)
                other[1][key] = value
                self.rejected(encode(other))

    def test_listener_origin_must_be_literal_canonical_loopback(self):
        for origin in (
            "https://127.0.0.1:4660", "http://localhost:4660",
            "http://127.0.0.2:4660", "http://127.0.0.1:0",
            "http://127.0.0.1:65536", "http://127.0.0.1:04660",
            "http://127.0.0.1:4660/", "http://127.0.0.1:4660?extra",
            "http://127.0.0.1@remote.example:4660", "http://[::1]:4660",
        ):
            with self.subTest(origin=origin):
                other = copy.deepcopy(self.events)
                other[2]["payload"]["origin"] = origin
                self.rejected(encode(other))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("emitter", type=Path)
    ap.add_argument("--collector", type=Path,
                    default=HERE.parent / "pr11e2e81-collector" / "assemble.py")
    args = ap.parse_args()
    EMITTER = args.emitter.resolve(strict=True)
    COLLECTOR = import_collector(args.collector.resolve(strict=True))
    unittest.main(argv=[str(Path(__file__))], verbosity=2)
