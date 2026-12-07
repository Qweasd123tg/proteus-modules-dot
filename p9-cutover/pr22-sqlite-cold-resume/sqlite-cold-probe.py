#!/usr/bin/env python3
"""Verify cold SQLite history with ordinary Core and an explicit local fake profile."""
import argparse
import hashlib
import json
import os
import pathlib
import signal
import sqlite3
import subprocess
import tempfile
import tomllib
if not __debug__:
    raise SystemExit('This probe requires Python assertions; omit -O')
parser = argparse.ArgumentParser(description=__doc__)
for role in ('core', 'core-source', 'worker', 'reference'):
    parser.add_argument('--' + role, type=pathlib.Path, required=True)
args = parser.parse_args()
core = args.core.resolve(strict=True)
src = args.core_source.resolve(strict=True)
worker = args.worker.resolve(strict=True)
ref = args.reference.resolve(strict=True)

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()
core_sha, worker_sha, ref_sha = map(sha, (core, worker, ref))
assert core_sha == '0ea1b4a50090b5fea3d26d9f3e377508d874bf3496194df178431f1876c44433'
assert worker_sha == '40374f06931e9e40d13928d7b974e2247152281a53f92e83a02ced4727237c6c'
assert ref_sha == '2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c'
core_tree = 'be97b2d7444449c40cf0aee8de2aaa33bad0b887'
profile = tomllib.loads(subprocess.check_output(['git', '-C', str(src), 'show', core_tree + ':examples/configs/proteus.one-component.example.toml'], text=True))
assert profile['active_provider'] == 'fake'
profile.pop('instructions', None)
profile['modules']['session_storage'] = 'sqlite'
storage = profile['components']['session-storage']
assert set(storage['exports']['session_storage']) == {'jsonl'}
storage['exports']['session_storage'] = {'sqlite': {}}
storage['command'] = str(worker)
profile['components']['reference-agent']['command'] = str(ref)
with tempfile.TemporaryDirectory(prefix='isolated-proteus-sqlite.') as t:
    root = pathlib.Path(t)
    temp = root / 'tmp'
    temp.mkdir()
    path = root / 'fixture.json'
    path.write_text(json.dumps(profile))
    base = [str(core), '--config', str(path), '--cwd', str(root)]
    env = dict(PATH='/usr/bin:/bin', LANG='C', TMPDIR=str(temp), **{k: str(root) for k in ('HOME', 'XDG_CONFIG_HOME', 'XDG_STATE_HOME', 'XDG_CACHE_HOME', 'XDG_DATA_HOME', 'PROTEUS_HOME')})
    pids = []

    def call(args, stdin=None):
        with subprocess.Popen(base + args, cwd=root, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.PIPE if stdin is not None else subprocess.DEVNULL, start_new_session=True) as p:
            pids.append(p.pid)
            try:
                out, err = p.communicate(input=stdin, timeout=30)
            except subprocess.TimeoutExpired:
                os.killpg(p.pid, signal.SIGTERM)
                try:
                    p.communicate(timeout=3)
                except subprocess.TimeoutExpired:
                    os.killpg(p.pid, signal.SIGKILL)
                    p.communicate()
                raise
            assert p.returncode == 0, err
            return out

    def SQL(db):
        with sqlite3.connect(db.as_uri() + '?mode=ro', uri=True, timeout=3) as c:
            c.execute('PRAGMA query_only = ON')
            assert c.execute('PRAGMA quick_check').fetchall() == [('ok',)]
            identity, = c.execute('SELECT schema_version,session_id FROM journal_identity WHERE singleton=1')
            rows = c.execute('SELECT sequence,record_id,hex(payload) FROM journal ORDER BY sequence').fetchall()
            assert rows and [a[0] for a in rows] == list(range(1, len(rows) + 1))
            for _, _, x in rows:
                json.loads(bytes.fromhex(x))
            return (identity, rows)

    def history(session, num):
        raw = call(['--resume-session', str(session), 'server', 'stdio'], '{"type":"history_summary","id":"cold-count"}\n{"type":"shutdown","id":"close"}\n')
        responses = {a['id']: a for msg in raw.splitlines() if msg.strip() and (a := json.loads(msg)).get('type') == 'response'}
        assert responses['cold-count']['ok'] and responses['cold-count']['output']['messages'] == num, responses
        assert responses['close']['ok'], responses
    first = 'First isolated SQLite test turn'
    second = 'Second isolated SQLite test turn after restart'
    assert 'Fake final answer.' in call(['--new-session', first])
    db, = root.rglob('journal.sqlite')
    assert not list(root.rglob('journal.jsonl'))
    ident, first_rows = SQL(db)
    history(db.parent, 2)
    assert SQL(db) == (ident, first_rows)
    assert 'Fake final answer.' in call(['--resume-session', str(db.parent), second])
    again, second_rows = SQL(db)
    assert ident == again and len(second_rows) > len(first_rows) and (second_rows[:len(first_rows)] == first_rows)
    history(db.parent, 4)
    assert SQL(db) == (ident, second_rows)
    payloads = '\n'.join((bytes.fromhex(x).decode('utf-8') for _, _, x in second_rows))
    for marker in (first, second):
        assert marker in payloads
    assert len(set(pids)) == 4 and (not list(root.rglob('journal.jsonl')))

    def digest(rows):
        return hashlib.sha256(json.dumps(rows, separators=(',', ':')).encode()).hexdigest()
    result = dict(core_tree=core_tree, core_cli_sha256=core_sha, worker_elf_sha256=worker_sha, reference_fixture_sha256=ref_sha, SQLite_schema_version=ident[0], separate_child_processes=len(set(pids)), messages=[2, 4], journal_rows=[len(first_rows), len(second_rows)], journal_digest=[digest(first_rows), digest(second_rows)], first_transcript_prefix_preserved=True, same_session_identity=True, read_only_queries_preserved_records=True, checks='separate start, open, continued turn, second open through stock CLI and stdio; tests use local fake model')
    print(json.dumps(result, indent=2))
