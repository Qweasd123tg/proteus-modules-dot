"""One disposable loopback response loss, after a genuine upstream HTTP reply.

The leased Core socket is kept alive until it replies. This does not simulate
the Core observing its own caller vanish mid-turn or prove cancellation.
"""
from dataclasses import dataclass
from http.client import HTTPConnection, RemoteDisconnected
from http.server import BaseHTTPRequestHandler, HTTPServer
from queue import Queue
from threading import Thread
import json


@dataclass(frozen=True)
class DroppedReply:
    sent: bytes
    status: int
    reply: bytes
    no_downstream_response: bool


def lose_reply(port, token, body, *, timeout=20):
    """Forward this exact one POST /send and consume, but never relay, its reply."""
    if not isinstance(body, bytes) or not 0 < len(body) <= 32768:
        raise ValueError('expected bounded synthetic JSON bytes')
    done = Queue()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            self.connection.settimeout(timeout)
            upstream = HTTPConnection('127.0.0.1', port, timeout=timeout)
            try:
                length = int(self.headers.get('Content-Length', 0))
                if length != len(body):
                    raise AssertionError('wrong synthetic body length')
                sent = self.rfile.read(length)
                if (self.path != '/send' or sent != body
                        or self.headers.get('Authorization') != f'Bearer {token}'):
                    raise AssertionError('unexpected loss-fault request')
                upstream.request('POST', '/send', sent, {
                    'Authorization': f'Bearer {token}', 'Content-Type': 'application/json'})
                answer = upstream.getresponse()
                raw = answer.read((2 << 20) + 1)
                if len(raw) > 2 << 20:
                    raise AssertionError('oversize upstream response')
                json.loads(raw)
                done.put((sent, answer.status, raw))
            except Exception as error:
                done.put(error)
            finally:
                upstream.close()
                self.close_connection = True  # no status line, headers or response body emitted

    with HTTPServer(('127.0.0.1', 0), Handler) as local:
        local.timeout = timeout
        worker = Thread(target=local.handle_request, daemon=True)
        worker.start()
        downstream = HTTPConnection('127.0.0.1', local.server_port, timeout=timeout + 1)
        downstream.request('POST', '/send', body, {'Authorization': f'Bearer {token}',
                                                   'Content-Type': 'application/json'})
        lost = False
        try:
            downstream.getresponse()
        except RemoteDisconnected:
            lost = True
        finally:
            downstream.close()
        evidence = done.get(timeout=timeout)
        worker.join(timeout)
        if worker.is_alive() or not lost:
            raise AssertionError('response-loss fixture did not actually close without delivering')
        if isinstance(evidence, Exception):
            raise evidence
        return DroppedReply(*evidence, no_downstream_response=True)
