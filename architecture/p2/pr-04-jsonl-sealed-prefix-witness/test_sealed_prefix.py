import errno
import os
from pathlib import Path
import select
import signal
import subprocess
import sys
import tempfile
import unittest

from sealed_prefix import (
    BINDING, HEAD_BYTES, Invalid, append, create_initial, encode, identity, inspect,
    recover_existing,
)


class PhysicalWitness(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="sealed-prefix-fixture.")
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)

    def path(self, name="one"):
        return self.directory / name

    def kill_at(self, phase, path):
        child = subprocess.Popen(
            [sys.executable, "-B", str(Path(__file__).with_name("sealed_prefix.py")),
             "worker", str(path), phase],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        try:
            ready, _, _ = select.select([child.stdout], [], [], 5)
            self.assertTrue(ready, f"no subprocess rendezvous for {phase}")
            self.assertEqual(child.stdout.readline().rstrip().decode(), phase)
            self.assertEqual(inspect(path).state, "HELD")
            self.assertEqual(recover_existing(path).state, "HELD")
            child.kill()
            self.assertEqual(child.wait(timeout=5), -signal.SIGKILL)
        finally:
            if child.poll() is None:
                child.kill()
            child.communicate(timeout=5)

    def check_unchanged(self, path, inspected, recovered, count=0, last=None):
        before = path.read_bytes()
        self.assertEqual(inspect(path).state, inspected)
        self.assertEqual(path.read_bytes(), before, "inspect mutated fixture")
        verified = recover_existing(path)
        self.assertEqual((verified.state, verified.count, verified.last), (recovered, count, last))
        self.assertEqual(path.read_bytes(), before, "explicit verify mutated logical bytes")

    def test_seven_process_crash_windows(self):
        cases = {
            "before-append": ("CANDIDATE_EMPTY", "VERIFIED_ABSENT", 0, None),
            "partial-row": ("UNCONFIRMED", "UNCONFIRMED", 0, None),
            "row-before-sync": ("UNCONFIRMED", "UNCONFIRMED", 0, None),
            "row-after-sync": ("UNCONFIRMED", "UNCONFIRMED", 0, None),
            "torn-seal": ("CORRUPT", "CORRUPT", 0, None),
            "seal-before-sync": ("CANDIDATE_PRESENT", "VERIFIED_PRESENT", 1, {"test-value": 42}),
            "seal-after-sync": ("CANDIDATE_PRESENT", "VERIFIED_PRESENT", 1, {"test-value": 42}),
        }
        for phase, expected in cases.items():
            with self.subTest(phase=phase):
                path = self.path(phase)
                create_initial(path)
                self.kill_at(phase, path)
                self.check_unchanged(path, *expected)

    def test_two_structurally_indistinguishable_seals_need_recovery(self):
        def failed_sync(fd):
            self.assertGreater(os.fstat(fd).st_size, HEAD_BYTES)
            raise OSError(errno.EIO, "injected recovery sync failure")

        received = []
        for phase in ("seal-before-sync", "seal-after-sync"):
            with self.subTest(phase=phase):
                path = self.path(phase)
                create_initial(path)
                self.kill_at(phase, path)
                before = path.read_bytes()
                received.append(before)
                state = recover_existing(path, sync=failed_sync)
                self.assertEqual((state.state, state.reason), ("UNCONFIRMED", "recovery sync failed"))
                self.assertEqual(path.read_bytes(), before)
                # This injection did not perform any syscall; it models an unavailable
                # verification, never resolution of an actual filesystem I/O error.
                self.check_unchanged(path, "CANDIDATE_PRESENT", "VERIFIED_PRESENT",
                                     count=1, last={"test-value": 42})
        self.assertEqual(*received, "sync outcome cannot be reconstructed from final bytes")

    def test_reopened_writer_requires_open_sync_before_writing(self):
        path = self.path()
        create_initial(path)
        self.kill_at("seal-before-sync", path)
        before = path.read_bytes()

        def failed_sync(_):
            raise OSError(errno.EIO, "injected open sync failure")

        with self.assertRaisesRegex(OSError, "injected open sync failure"):
            append(path, 2, open_sync=failed_sync)
        self.assertEqual(path.read_bytes(), before)

    def test_even_empty_candidate_needs_proof_of_recovery_sync(self):
        path = self.path()
        create_initial(path)
        before = path.read_bytes()

        def failed_sync(_):
            raise OSError(errno.EIO, "injected recovery sync failure")

        self.assertEqual(inspect(path).state, "CANDIDATE_EMPTY")
        self.assertEqual(recover_existing(path, sync=failed_sync).state, "UNCONFIRMED")
        self.assertEqual(path.read_bytes(), before)

    def test_lost_final_complete_row_is_not_verified_absence(self):
        path = self.path()
        create_initial(path)
        self.assertEqual(append(path, 1), 1)
        one_row_size = path.stat().st_size
        self.assertEqual(append(path, {"value": 2}), 2)
        self.check_unchanged(path, "CANDIDATE_PRESENT", "VERIFIED_PRESENT",
                             count=2, last={"value": 2})
        with path.open("r+b") as handle:
            handle.truncate(one_row_size)
        self.check_unchanged(path, "CORRUPT", "CORRUPT")

    def test_missing_foreign_and_unrecognized_files_never_mean_absent(self):
        path = self.path()
        self.assertEqual(inspect(path).state, "UNAVAILABLE")
        self.assertEqual(recover_existing(path).state, "UNAVAILABLE")
        self.assertFalse(path.exists())
        create_initial(path)
        before = path.read_bytes()
        for foreign in (identity("other-scope", "test-log", "first-incarnation"),
                        identity("test-scope", "other-log", "first-incarnation"),
                        identity("test-scope", "test-log", "second-incarnation")):
            self.assertNotEqual(foreign, BINDING)
            self.assertEqual(inspect(path, foreign).state, "CORRUPT")
            self.assertEqual(recover_existing(path, foreign).state, "CORRUPT")
        self.assertEqual(path.read_bytes(), before)
        path.write_bytes(b'old format\n')
        self.check_unchanged(path, "CORRUPT", "CORRUPT")

    def test_tampered_committed_bytes_fail_closed(self):
        path = self.path()
        create_initial(path)
        append(path, 1)
        with path.open("r+b") as handle:
            handle.seek(HEAD_BYTES)
            handle.write(encode({"seq": 1, "value": 9}))
        self.check_unchanged(path, "CORRUPT", "CORRUPT")

    def test_valid_older_seal_never_hides_either_tail_after_prior_commit(self):
        for tail in (b'{"seq":2', b'{"seq":2,"value":2}\n', b'not-json\n'):
            with self.subTest(tail=tail):
                path = self.path(name=str(len(tail)))
                create_initial(path)
                append(path, 1)
                with path.open("ab") as handle:
                    handle.write(tail)
                self.check_unchanged(path, "UNCONFIRMED", "UNCONFIRMED")
                with self.assertRaisesRegex(Invalid, "cannot implicitly resolve"):
                    append(path, 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
