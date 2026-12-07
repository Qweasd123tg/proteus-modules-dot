from dataclasses import replace
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import subprocess
import sys
from threading import Thread
import unittest

from blackhole import lose_reply
from oracle import ExitProof, ProcessIdentity, digest, one_terminal, parse_reply


class UnitControls(unittest.TestCase):
    def test_actual_loopback_response_loss_with_identical_bytes(self):
        payload = b'{ "id": "a", "text": "test", "session_dir": "/test/stamped" }'
        result = b'{"type":"response","id":"a","ok":true,"output":null}'
        seen = []

        class BackendEcho(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                seen.append((self.path, self.rfile.read(int(self.headers['Content-Length']))))
                data = result if len(seen) == 1 else b'{"type":"response","id":"a","ok":false,"error":"closed"}'
                self.send_response(200)
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        with HTTPServer(('127.0.0.1', 0), BackendEcho) as srv:
            thread = Thread(target=lambda: srv.serve_forever(poll_interval=.01), daemon=True)
            thread.start()
            try:
                lost = lose_reply(srv.server_port, 'synthetic-only', payload, timeout=2)
                self.assertTrue(lost.no_downstream_response)
                self.assertEqual(lost.reply, result)
                parse_reply(lost.status, json.loads(lost.reply), 'a', positive=True)
                retry = HTTPConnection('127.0.0.1', srv.server_port, timeout=2)
                try:
                    retry.request('POST', '/send', lost.sent)
                    answer = retry.getresponse()
                    parse_reply(answer.status, json.loads(answer.read()), 'a', positive=False)
                finally:
                    retry.close()
                self.assertEqual(seen, [('/send', payload), ('/send', payload)])
            finally:
                srv.shutdown()
                thread.join(2)

    def test_literal_v1_controller_rejects_partial_or_duplicated_or_wrong_hash(self):
        def message(key, role, text):
            return {'id': key, 'role': role, 'parts': [{'part_id': key + '-part', 'payload': {'Text': {'text': text}}}]}

        old_history = [message('seed-u', 'User', 'old'), message('seed-a', 'Assistant', 'old answer')]
        pair = [message('user', 'User', 'canary text'), message('answer', 'Assistant', 'Fake final answer.')]
        new_history = old_history + pair
        previous = {'session_seq': 2, 'history_revision': 4}
        current = {'session_seq': 3, 'history_revision': 5}
        body = {'version': 1, 'binding': {'operation_id': 'term', 'opened_record_id': 'open',
                                      'attribution': {'execution_id': 'exec'}},
                'expected': previous, 'history': {'kind': 'append', 'messages': pair}, 'output': {}}
        serialized = json.dumps(body, separators=(',', ':'), sort_keys=True).encode()
        outer = b'{"body":' + serialized + b',"body_sha256":"' + digest(serialized).encode() + b'"}'
        ph = bytes(range(32))
        raw = bytes(16) + ph + outer
        new_receipt = {'current': current, 'predecessor': previous,
                       'owner': {'terminal_operation_id': 'term', 'opened_id': 'open', 'execution_id': 'exec'},
                       'body_sha256': digest(outer), 'record_sha256': ph.hex()}
        old = ({'current': previous}, 'anchor', [(1, 'one', b'first'), (2, 'two', b'second')], [1, 2], ['fact'], b'old')
        new = (new_receipt, 'anchor', old[2] + [(3, 'term', raw)], [1, 2, 3], ['fact', 'fresh'], b'new')
        self.assertEqual(one_terminal(old, new, old_history, new_history, 'canary text'), current)
        with self.assertRaisesRegex(AssertionError, 'wrong|not append|duplicated|reordered'):
            one_terminal(old, new, old_history, new_history + pair, 'canary text')
        with self.assertRaisesRegex(AssertionError, 'inner terminal literal'):
            outer_mutated = outer[:-3] + b'x"}'
            record = (3, 'term', bytes(16) + ph + outer_mutated)
            forged = (dict(new[0], body_sha256=digest(outer_mutated)), new[1], old[2] + [record], *new[3:])
            one_terminal(old, forged, old_history, new_history, 'canary text')
        with self.assertRaisesRegex(AssertionError, 'not append'):
            one_terminal(old, (dict(new[0], current=previous), *new[1:]), old_history, new_history, 'canary text')

    def test_process_identity_wait_before_claiming_exit(self):
        # A tiny disposable Python EOF control, not a process started by Core.
        with subprocess.Popen([sys.executable, '-I', '-c', 'import sys; sys.stdin.buffer.read()'],
                              stdin=subprocess.PIPE) as child:
            identity = ProcessIdentity.read(child.pid)
            self.assertTrue(identity.actual_binary.is_absolute())
            control = ExitProof(identity, (identity,), (), 0, True)
            with self.assertRaisesRegex(AssertionError, 'still live'):
                control.check()
            child.stdin.close()
            self.assertEqual(child.wait(timeout=5), 0)
            control.check()
            with self.assertRaisesRegex(AssertionError, 'native exit proof'):
                replace(control, no_signal=False).check()


if __name__ == '__main__':
    unittest.main(verbosity=2)
