from argparse import Namespace
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from runner import Target, argv_for, manufacturing, process_summary


SELECTED = 'fa000000-0000-0000-0000-000000000001'
ORDINARY = 'fa000000-0000-0000-0000-000000000002'
ARM_FLAGS = ['--workspace-confirmed-text-once', '/fixture/sessions/selected',
             '--workspace-confirmed-text-uuid', SELECTED]
LANE = {'group': (Path('/fixture/workspace'), Path('/fixture/config/profile.json'), {},
                  Path('/fixture/sessions/selected'), SELECTED),
        'neighbor': (Path('/fixture/sessions/ordinary'), ORDINARY, {})}


class BuildDigest:
    @staticmethod
    def sha(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()


class RunnerControls(unittest.TestCase):
    def test_argv_routes_armed_and_cold_without_default_server_fallback(self):
        release = Path('/fixture/runtime/releases/a')
        active = argv_for(release, LANE, 'known-synthetic-only', arm=Target(LANE['group'][3], SELECTED))
        cold = argv_for(release, LANE, 'known-synthetic-only')
        self.assertEqual(active[5:11], ['--workspace-only', '--workspace-confirmed-reads', *ARM_FLAGS])
        self.assertEqual(cold[5:9], ['--workspace-only', '--workspace-confirmed-reads', 'server', 'http'])
        self.assertEqual(active[11:], cold[7:])
        base = argv_for(release, LANE, 'known-synthetic-only', stock_baseline=True)
        self.assertEqual(base[5:11], ['--resume-session', '/fixture/sessions/ordinary',
                                      '--expect-session-id', ORDINARY, 'server', 'http'])
        self.assertNotIn('--new-session', active + cold + base)
        self.assertNotIn('--workspace-confirmed-text-once', cold + base)

    def test_arm_cannot_be_the_other_known_chat_or_uuid(self):
        release = Path('/fixture/runtime/releases/a')
        for arm in (Target(LANE['neighbor'][0], ORDINARY), Target(LANE['group'][3], ORDINARY),
                    Target(LANE['neighbor'][0], SELECTED)):
            with self.subTest(arm=arm), self.assertRaisesRegex(AssertionError, 'not the exclusively seeded'):
                argv_for(release, LANE, 'token', arm=arm)
        with self.assertRaisesRegex(AssertionError, 'baseline cannot be armed'):
            argv_for(release, LANE, 'token', arm=Target(LANE['group'][3], SELECTED), stock_baseline=True)

    def test_reader_writer_and_worker_inputs_are_all_required(self):
        with tempfile.TemporaryDirectory(prefix='e77-helper-') as path:
            root = Path(path)
            opts = Namespace(worker_pin=root / 'worker', reader_descriptor=root / 'reader',
                             writer_descriptor=root / 'writer')
            work = {'bytes': 12, 'sha256': 'known-ELF-digest'}
            role = 'worker'
            opts.worker_pin.write_text(json.dumps(dict(work, role=role)))
            descriptor = {'component_id': 'e2d56-storage', 'component': {'command': 'worker'}}
            for path in (opts.reader_descriptor, opts.writer_descriptor):
                path.write_text(json.dumps(descriptor))
            pins = {'worker_input_sha256': BuildDigest.sha(opts.worker_pin),
                    'descriptor_input_sha256': BuildDigest.sha(opts.reader_descriptor),
                    'writer_descriptor_input_sha256': BuildDigest.sha(opts.writer_descriptor)}
            receipt = {'manufacturing_inputs': pins}
            self.assertEqual(manufacturing(BuildDigest, opts, receipt, work, role), (descriptor, descriptor))
            for key in pins:
                with self.subTest(key=key), self.assertRaisesRegex(AssertionError, key):
                    manufacturing(BuildDigest, opts,
                                  {'manufacturing_inputs': {k: v for k, v in pins.items() if k != key}},
                                  work, role)
            with self.assertRaisesRegex(AssertionError, 'metadata does not match'):
                manufacturing(BuildDigest, opts, receipt, dict(work, bytes=11), role)

    def test_selected_mode_is_shared_even_when_unarmed_and_all_must_retire(self):
        @dataclass(frozen=True)
        class Seen:
            pid: int
            alive: bool = False

            def retired(self):
                return not self.alive

        stock = {Seen(30)}
        self.assertEqual(process_summary(stock, {Seen(n) for n in range(7)}, set(), armed=True), 7)
        self.assertEqual(process_summary(stock, {Seen(0), Seen(1)}, set(), armed=False), 2)
        self.assertEqual(process_summary(stock, set(), set(), armed=False), 0)
        with self.assertRaisesRegex(AssertionError, 'not yield a selected-mode'):
            process_summary(stock, set(), set(), armed=True)
        for role in ('stock', 'selected', 'other'):
            seen = {name: {Seen(50, True)} if name == role else {Seen(1)}
                    for name in ('stock', 'selected', 'other')}
            with self.subTest(role=role), self.assertRaisesRegex(AssertionError, 'still exists'):
                process_summary(seen['stock'], seen['selected'], seen['other'], armed=False)


if __name__ == '__main__':
    unittest.main(verbosity=2)
