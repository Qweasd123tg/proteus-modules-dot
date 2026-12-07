import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import unittest

from mixed import denied, exact_ack, read_exact
from witness import NoWrites, install_relay, model_rows, stock_records, wire_shape


UUID = 'ba000000-0000-0000-0000-000000000001'


def model_frame(name, *items, streaming=True, slot='model'):
    # Host w/v3 invocation_request() + typed ProcessModelInput reconstruction,
    # not a raw native capture. Keep DTO fields the classifier observes exact.
    rows = [{'role': role, 'parts': [{'payload': {'Text': {'text': text}}} for text in pieces]}
            for role, pieces in items]
    return {'jsonrpc': '2.0', 'id': 'h:7:12', 'method': name, 'params': {
        'export': {'slot': slot, 'module_id': 'fake'},
        'lineage': {'root_invocation_id': 'h:7:1', 'parent_invocation_id': 'h:7:1', 'depth': 1},
        'params': {'request': {'operation': 'complete', 'messages': rows}, 'stream': streaming}}}


class IndependentControls(unittest.TestCase):
    def test_model_relay_forwards_exact_serialized_bytes_and_only_logs_model_invocation(self):
        with tempfile.TemporaryDirectory(prefix='e74-helper-') as root:
            root = Path(root)
            dummy = root / 'fake-line-echo'
            dummy.write_text('#!/usr/bin/python3 -I\nimport sys\nsys.stdout.buffer.write(sys.stdin.buffer.read())\n')
            dummy.chmod(0o700)
            hash_ = hashlib.sha256(dummy.read_bytes()).hexdigest()
            relay, tap = install_relay(root, dummy, hash_)
            payload = [model_frame('stream', ('User', ['a seed with no test marker'])),
                       model_frame('describe', ('User', ['e74-ordinary-jsonl-0'])),
                       model_frame('invoke', ('User', ['e74-ordinary-jsonl-0']), slot='tool'),
                       model_frame('stream', ('User', ['e74-ordinary-jsonl-0']), streaming=False),
                       model_frame('invoke', ('User', ['e74-ordinary-jsonl-1'])),
                       model_frame('stream', ('User', ['e74-ordinary-jsonl-', '1']),
                                   ('Assistant', ['not a user marker e74-refused-sqlite-0']))]
            raw = b''.join(json.dumps(frame).encode() + b'\n' for frame in payload)
            result = subprocess.run([relay], input=raw, capture_output=True, timeout=8, check=True)
            self.assertEqual(result.stdout, raw)
            self.assertEqual(model_rows(tap), ((), ('e74-ordinary-jsonl-0',), ('e74-ordinary-jsonl-1',)))
            self.assertNotIn(b'no test marker', tap.read_bytes())
            self.assertNotIn(b'e74-refused-sqlite-0', tap.read_bytes())

    def test_canonical_user_labels_ignore_quotes_metadata_and_method_decoys(self):
        frame = model_frame('stream', ('User', ['e74-ordinary-sqlite-0 preferred']),
                            ('Assistant', ['e74-refused-jsonl-0']),
                            ('User', ['e74-refused-', 'sqlite-1']))
        frame['params']['params']['request']['metadata'] = {'str': 'e74-refused-jsonl-1'}
        self.assertEqual(wire_shape(frame), ['e74-refused-sqlite-1'])
        self.assertIsNone(wire_shape(dict(frame, method='invoke')))
        self.assertIsNone(wire_shape(dict(frame, method='estimate_input')))
        self.assertIsNone(wire_shape(dict(frame, id=None)))

    def test_independent_jsonl_and_sqlite_reader_refuse_wrong_row_identity(self):
        with tempfile.TemporaryDirectory(prefix='e74-helper-') as root:
            root = Path(root)
            header = dict(schema_version=21, session_seq=1, record_id='record', session_id=UUID)
            line = json.dumps(dict(header, kind='turn_opened')).encode() + b'\n'
            (root / 'journal.jsonl').write_bytes(line)
            self.assertEqual(stock_records(root, 'jsonl', UUID), ((line,), ('turn_opened',)))
            path = root / 'journal.sqlite'
            db = sqlite3.connect(path)
            db.executescript('CREATE TABLE journal_identity (schema_version, session_id);'
                             'CREATE TABLE journal (sequence, record_id, payload);')
            db.execute('INSERT INTO journal_identity VALUES (?,?)', (21, UUID))
            encoded = json.dumps(dict(header, entry={'kind': 'turn_opened'})).encode()
            db.execute('INSERT INTO journal VALUES (?,?,?)', (1, 'record', encoded))
            db.commit()
            self.assertEqual(stock_records(root, 'sqlite', UUID), ((encoded,), ('turn_opened',)))
            db.execute("UPDATE journal SET record_id='wrong'")
            db.commit()
            with self.assertRaisesRegex(RuntimeError, 'physical row key'):
                stock_records(root, 'sqlite', UUID)
            db.close()

    def test_watcher_detects_mutation_even_if_original_bytes_restored(self):
        with tempfile.TemporaryDirectory(prefix='e74-helper-') as root:
            root = Path(root)
            watched = root / 'journal'
            watched.write_bytes(b'old')
            with NoWrites((watched,)) as monitor:
                (root / 'foreign').write_bytes(b'unrelated')
                self.assertTrue(monitor.untouched())
                ghost = root / 'fake-data'
                ghost.write_bytes(b'old')
                ghost.replace(watched)
                self.assertEqual(watched.read_bytes(), b'old')
                self.assertFalse(monitor.untouched())

    def test_correlation_and_full_canonical_history_reject_wrong_results(self):
        failure = {'type': 'response', 'id': 'test', 'ok': False, 'error': 'read-only', 'output': None}
        self.assertTrue(denied(200, failure))
        self.assertFalse(denied(404, failure))
        self.assertEqual(exact_ack(200, failure, 'test', accepted=False), 'read-only')
        with self.assertRaisesRegex(RuntimeError, 'did not acknowledge'):
            exact_ack(200, failure, 'other', accepted=False)
        canonical = {'role': 'User', 'id': 'row', 'parts': [{'payload': {'Text': {'text': 'test'}}}]}
        canonical_rows = [canonical, dict(canonical, role='Assistant', id='answer')]
        human = [{'message_id': row['id'], 'role': row['role'].lower(), 'text': 'test', 'streaming': False}
                 for row in canonical_rows]

        def http(route, *, expected):
            self.assertEqual(expected, 200)
            if route.startswith('/conversation?'):
                return {'source': {'session_id': UUID, 'revision': 3},
                        'conversation': {'messages': canonical_rows}}
            return human

        self.assertEqual(read_exact(http, '/synthetic', UUID, must_be=canonical_rows, revision=3), canonical_rows)
        with self.assertRaisesRegex(RuntimeError, 'receiver head'):
            read_exact(http, '/synthetic', UUID, revision=4)
        human[1]['text'] = 'other'
        with self.assertRaisesRegex(RuntimeError, 'canonical message'):
            read_exact(http, '/synthetic', UUID)


if __name__ == '__main__':
    unittest.main(verbosity=2)
