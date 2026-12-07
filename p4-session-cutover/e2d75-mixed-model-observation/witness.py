"""Independent stock journal, model IPC, and selected-no-write observations."""
import contextlib
import ctypes
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import struct
import subprocess
import sys


def need(ok, why):
    if not ok:
        raise RuntimeError(why)


MAX_LOG = 1 << 20
MAX_FRAME = 8 << 20
MODEL_MARKERS = frozenset(f'e74-{kind}-{backend}-{order}'
                          for kind in ('ordinary', 'refused')
                          for backend in ('jsonl', 'sqlite') for order in (0, 1))


def wire_shape(frame):
    # v3 carries the role-specific method unchanged. `invoke` is the tool
    # contract's method; Model::stream sends `stream`, even when stream=false.
    if (not isinstance(frame, dict) or frame.get('jsonrpc') != '2.0'
            or frame.get('method') != 'stream' or not isinstance(frame.get('id'), str)):
        return None
    params = frame.get('params')
    export = params.get('export') if isinstance(params, dict) else None
    if not isinstance(export, dict) or export.get('slot') != 'model':
        return None
    # Log one classification, never contents, auth, or raw metadata. Match
    # only exact, finite canaries in the actual CanonicalModelRequest User
    # messages, not labels quoted by Assistant, metadata or unrelated fields.
    typed = params.get('params')
    request = typed.get('request') if isinstance(typed, dict) else None
    messages = request.get('messages') if isinstance(request, dict) else None
    seen = set()
    for row in messages if isinstance(messages, list) else ():
        if not isinstance(row, dict) or row.get('role') != 'User' or not isinstance(row.get('parts'), list):
            continue
        spans = []
        for part in row['parts']:
            payload = part.get('payload') if isinstance(part, dict) else None
            node = payload.get('Text') if isinstance(payload, dict) else None
            text = node.get('text') if isinstance(node, dict) else None
            if isinstance(text, str):
                spans.append(text)
        candidate = ''.join(spans)
        if candidate in MODEL_MARKERS:
            seen.add(candidate)
    # Empty list still counts a real model entry frame (for example seeding).
    return sorted(seen)


def relay(executable, expected_hash, tap):
    """Forward the pinned local model process's wire unchanged; record model invokes only."""
    with open(executable, 'rb') as source:
        need(hashlib.file_digest(source, 'sha256').hexdigest() == expected_hash,
             'reference component no longer matches its pin')
    with subprocess.Popen([executable], stdin=subprocess.PIPE) as child:
        try:
            for frame in iter(lambda: sys.stdin.buffer.readline(MAX_FRAME + 1), b''):
                need(len(frame) <= MAX_FRAME and frame.endswith(b'\n'), 'bad fixture stdin framing')
                labels = wire_shape(json.loads(frame))
                if labels is not None:
                    with open(tap, 'ab', buffering=0) as logfile:
                        need(os.fstat(logfile.fileno()).st_size < MAX_LOG, 'model tap overflow')
                        logfile.write(json.dumps({'labels': labels}).encode() + b'\n')
                child.stdin.write(frame)
                child.stdin.flush()
            child.stdin.close()
            return child.wait(timeout=5)
        finally:
            if child.poll() is None:
                child.terminate()  # only the private relay's direct disposable child
                try:
                    child.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    child.kill()


def install_relay(root, reference, ref_hash):
    tap = root / 'model-invocations.jsonl'
    tap.touch(mode=0o600, exist_ok=False)
    wrapper = root / 'probe-model'
    with wrapper.open('x') as executable:
        executable.write('#!/usr/bin/python3 -I\n' + Path(__file__).read_text())
        # __main__ relay never executes a caller's commands; argv is hard-wired
        # to this fixture's absolute pinned model plus its own disposable log.
        args = (str(reference), ref_hash, str(tap))
        executable.write(f'\nif __name__ == "__main__":\n    raise SystemExit(relay(*{args!r}))\n')
    wrapper.chmod(0o700)
    return wrapper, tap


def model_rows(tap):
    with tap.open('rb') as file:
        data = file.read(MAX_LOG + 1)
    need(len(data) <= MAX_LOG and (not data or data.endswith(b'\n')), 'partial/oversize model tap')
    rows = tuple(tuple(record['labels']) for record in map(json.loads, data.splitlines()))
    need(all(set(labels) <= set(MODEL_MARKERS) for labels in rows), 'unexpected model tap content')
    return rows


def stock_records(slot, backend, uuid):
    """Read the ordinary journal directly, not via Core, the worker, or cached view."""
    if backend == 'jsonl':
        data = (slot / 'journal.jsonl').read_bytes()
        need(data and data.endswith(b'\n'), 'ordinary JSONL has an uncommitted suffix')
        encoded = data.splitlines(keepends=True)
    elif backend == 'sqlite':
        path = slot / 'journal.sqlite'
        with contextlib.closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=2)) as db:
            db.execute('PRAGMA trusted_schema=OFF')
            db.execute('PRAGMA query_only=ON')
            db.execute('BEGIN')
            identity, = db.execute('SELECT schema_version, session_id FROM journal_identity')
            need(identity == (21, uuid), 'stock SQLite journal changed identity/version')
            sql = db.execute('SELECT sequence,record_id,payload FROM journal ORDER BY sequence').fetchall()
            encoded = [raw for _, _, raw in sql]
    else:
        raise AssertionError('unknown synthetic stock journal')
    rows = list(map(json.loads, encoded))
    need(rows and all(row['session_id'] == uuid and row['schema_version'] == 21
                      and row['session_seq'] == i for i, row in enumerate(rows, 1)),
         'normal stock journal schema, identity or sequence changed')
    if backend == 'sqlite':
        need([(seq, key) for seq, key, _ in sql] == [(row['session_seq'], row['record_id']) for row in rows],
             'stock SQLite physical row key disagrees with encoded record')
    return tuple(encoded), tuple(row['kind'] if backend == 'jsonl' else row['entry']['kind'] for row in rows)


class NoWrites:
    """Real Linux kernel notification on disposable donor main journals/Control.

    This catches successful write/rename/delete events even if final hashes are
    restored. It cannot prove that no writer constructor briefly ran.
    """
    MASK = (0x00000002 | 0x00000008 | 0x00000040 | 0x00000080 | 0x00000100 | 0x00000200
            | 0x00000400 | 0x00000800)
    FAILURE = 0x00004000 | 0x00008000  # overflow, watch invalidated

    def __init__(self, paths):
        self.parents = {}
        self.paths = tuple(paths)

    def __enter__(self):
        api = ctypes.CDLL(None, use_errno=True)
        self.fd = api.inotify_init1(os.O_NONBLOCK | os.O_CLOEXEC)
        if self.fd < 0:
            raise OSError(ctypes.get_errno(), 'inotify init')
        try:
            for path in self.paths:
                wd = api.inotify_add_watch(self.fd, os.fsencode(path.parent), self.MASK)
                if wd < 0:
                    raise OSError(ctypes.get_errno(), 'inotify add watch')
                self.parents.setdefault(wd, set()).add(os.fsencode(path.name))
            return self
        except BaseException:
            os.close(self.fd)
            raise

    def untouched(self):
        while True:
            try:
                data = os.read(self.fd, 65536)
            except BlockingIOError:
                return True
            offset = 0
            while offset < len(data):
                wd, mask, _, count = struct.unpack_from('=iIII', data, offset)
                offset += 16
                name = data[offset:offset + count].rstrip(b'\0')
                offset += count
                if mask & self.FAILURE or not name or name in self.parents.get(wd, ()):
                    return False

    def __exit__(self, *_):
        os.close(self.fd)
