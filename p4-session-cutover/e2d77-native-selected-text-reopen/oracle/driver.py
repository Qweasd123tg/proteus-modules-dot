"""Synthetic mixed-write acceptance driver, awaiting private native start/arm adapter."""
from dataclasses import dataclass
from http.client import HTTPConnection
import json
from pathlib import Path
from typing import Callable
from urllib.parse import urlencode

from blackhole import lose_reply
from oracle import (ExitProof, ProcessIdentity, Target, as_text, need, one_terminal,
                    parse_reply)


@dataclass(frozen=True)
class Fixture:
    backend: str
    selected: Target
    ordinary: Target
    workspace: Path
    baseline_selected: list
    baseline_ordinary: list
    # Two repeatable independent observations, not used to construct requests:
    receiver: Callable[[int], tuple]     # E63 durable() on actual Control + receiver DB
    protected: Callable[[], object]       # donor, sibling, custody, prefs, inventory
    model: Callable[[], tuple]            # model stdio relay, function calls not text logs


def bytes_of(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':')).encode()


def call(live, route, body=None, *, authorized=True):
    need(ProcessIdentity.read(live.core.pid) == live.core, 'listener no longer belongs to the same Core')
    conn = HTTPConnection('127.0.0.1', live.port, timeout=20)
    headers = {'Content-Type': 'application/json'}
    if authorized:
        headers['Authorization'] = 'Bearer ' + live.token
    try:
        conn.request('GET' if body is None else 'POST', route, body, headers)
        answer = conn.getresponse()
        raw = answer.read((2 << 20) + 1)
        need(len(raw) <= 2 << 20, 'oversize synthetic response')
        return answer.status, json.loads(raw)
    finally:
        conn.close()


def read_exact(live, target, expected, revision=None):
    query = '?' + urlencode({'session_dir': str(target.path)})
    status, conversation = call(live, '/conversation' + query)
    need(status == 200 and conversation['source']['session_id'] == target.uuid,
         'expected exact UUID from independent live view')
    if revision is not None:
        need(conversation['source']['revision'] == revision, 'revealed the wrong confirmed revision')
    rows = conversation['conversation']['messages']
    if expected is not None:
        need(rows == expected, 'canonical transcript differs from oracle')
    status, transcript = call(live, '/history' + query)
    need(status == 200 and len(transcript) == len(rows), 'history endpoint disagrees with canonical view')
    for row, expected_row in zip(transcript, rows, strict=True):
        need(row['message_id'] == expected_row['id'] and row['role'] == expected_row['role'].lower()
             and row['text'] == as_text(expected_row) and row['streaming'] is False,
             'history row lost exact id/role/text/settled state')
    return rows


def neutral(live, fixture):
    status, reply = call(live, '/bootstrap')
    need(status == 200 and reply == {'session_dir': None, 'cwd': str(fixture.workspace)},
         'not a neutral listener; a draft or automatic selection may have opened')
    status, catalog = call(live, '/sessions')
    need(status == 200 and len(catalog) == 1
         and (catalog[0]['session_dir'], catalog[0]['session_id']) ==
         (str(fixture.ordinary.path), fixture.ordinary.uuid), 'ordinary-only catalog changed')


def resume(live, fixture, target, rid, *, expected_id=None, positive=True):
    document = {'id': rid, 'session_dir': str(target.path),
                'expected_session_id': target.uuid if expected_id is None else expected_id}
    status, response = call(live, '/resume', bytes_of(document))
    outcome = parse_reply(status, response, rid, positive=positive)
    if positive:
        need((outcome['session_dir'], outcome['workspace_path']) == (str(target.path), str(fixture.workspace)),
             'exact Resume was replaced or redirected')
    return outcome


def denied_send(live, payload):
    status, reply = call(live, '/send', payload)
    return parse_reply(status, reply, json.loads(payload)['id'], positive=False)


def body(target, rid, text):
    return bytes_of({'id': rid, 'session_dir': str(target.path), 'text': text})


def checked_exit(live):
    proof: ExitProof = live.exit_proof
    need(proof.core == live.core, 'exit proof belongs to a different listener')
    expected = live.core.actual_binary.parent / 'bin' / 'proteus-session-storage-module'
    need(all(worker.actual_binary == expected for worker in (*proof.stock_workers, *proof.observed_selected_workers)),
         'tracked process was not the actual paired package storage worker')
    proof.check()
    return proof


def exercise(fixture, start, *, ordinary_first):
    """One real armed owner and one unarmed new owner, through actual HTTP.

    `start(arm: Target | None)` is supplied by the native owner: returns a
    context manager yielding `.core` (observed ProcessIdentity), `.port`, and
    `.token`; after `with`, `.exit_proof` is the observed ExitProof. It must
    refuse every run against a user setup, not derive arm from HTTP or supply
    arbitrary content. No such product/native adapter is faked in this file.
    """
    selected, ordinary = fixture.selected, fixture.ordinary
    need(fixture.backend in ('jsonl', 'sqlite') and selected != ordinary
         and selected.path.parent == ordinary.path.parent and selected.uuid != ordinary.uuid,
         'fresh same-workspace two-donor fixture required')
    old = fixture.receiver(2)
    stable = fixture.protected()
    model_before = fixture.model()
    old_revision = old[0]['current']['history_revision']
    seen_history = fixture.baseline_selected
    need(len(seen_history) == 6 and len(fixture.baseline_ordinary) == 2, 'not one fresh E65/E67 seed per case')
    attach_order = (ordinary, selected) if ordinary_first else (selected, ordinary)
    suffix = f'{fixture.backend}-{int(ordinary_first)}'
    marker = f'e76-selected-{suffix}'
    negative = f'e76-refused-{suffix}'
    rid = f'e76-send-{suffix}'
    payload = body(selected, rid, marker)

    with start(arm=selected) as first:
        neutral(first, fixture)
        # No prior attach, wrong saved occupant, or nonexact address can spend
        # the arm; a subsequent valid attempt below is the positive control.
        denied_send(first, body(selected, 'before-attach', negative))
        resume(first, fixture, selected, 'wrong-saved-id', expected_id=ordinary.uuid, positive=False)
        resume(first, fixture, ordinary, 'wrong-stock-id', expected_id=selected.uuid, positive=False)
        need(call(first, '/send', body(selected, 'unauthorized', negative), authorized=False)[0] == 401,
             'synthetic Send passed a missing bearer')
        for index, target in enumerate(attach_order):
            resume(first, fixture, target, f'attach-{index}')
        read_exact(first, selected, seen_history, old_revision)
        read_exact(first, ordinary, fixture.baseline_ordinary)
        raw_alias = f'{selected.path.parent}/./{selected.path.name}'
        denied_send(first, bytes_of({'id': 'wrong-spelling', 'session_dir': raw_alias, 'text': negative}))
        need(fixture.receiver(2) == old and fixture.protected() == stable and fixture.model() == model_before,
             'before-attach/wrong identity/alias/authorization touched storage or model')

        need(ProcessIdentity.read(first.core.pid) == first.core, 'wrong Core before loss injection')
        lost = lose_reply(first.port, first.token, payload)
        need(ProcessIdentity.read(first.core.pid) == first.core, 'different Core replied through the loss relay')
        need(lost.sent == payload and lost.no_downstream_response,
             'the client-facing failure did not drop the intended reply')
        parse_reply(lost.status, json.loads(lost.reply), rid, positive=True)
        committed = fixture.receiver(3)
        after_model = fixture.model()
        model_delta = after_model[len(model_before):]
        need(after_model[:len(model_before)] == model_before and len(model_delta) == 1
             and marker in model_delta[0] and negative not in model_delta[0],
             'one real model invocation for this exact selected text was not observed')
        # Identical bytes and ID once the client believes the send failed. This
        # must not construct an independent second attempt or write another row.
        denied_send(first, lost.sent)
        need(fixture.receiver(3) == committed and fixture.model() == after_model
             and fixture.protected() == stable, 'duplicate after reply loss moved durable state or invoked model')
        # E74 snapshot attach must be proven again, never patched from an ACK.
        resume(first, fixture, selected, 'revalidate-after-send')
        next_revision = committed[0]['current']['history_revision']
        new_history = read_exact(first, selected, None, next_revision)
        one_terminal(old, committed, seen_history, new_history, marker)
        read_exact(first, ordinary, fixture.baseline_ordinary)
        neutral(first, fixture)

    first_exit = checked_exit(first)
    need(fixture.receiver(3) == committed and fixture.protected() == stable and fixture.model() == after_model,
         'normal completion/shutdown changed settled receipts')

    with start(arm=None) as cold:
        need(cold.core != first.core and cold.core.actual_binary == first.core.actual_binary,
             'cold observer was not an independent owner of the same exact installation')
        neutral(cold, fixture)
        for index, target in enumerate(reversed(attach_order)):
            resume(cold, fixture, target, f'cold-attach-{index}')
        read_exact(cold, selected, new_history, next_revision)
        read_exact(cold, ordinary, fixture.baseline_ordinary)
        denied_send(cold, lost.sent)
        need(fixture.receiver(3) == committed and fixture.protected() == stable and fixture.model() == after_model,
             'unarmed cold retry duplicated the selected turn or disturbed the sibling')

    checked_exit(cold)
    need(fixture.receiver(3) == committed and fixture.protected() == stable and fixture.model() == after_model,
         'cold shutdown disturbed native receiver proof')
    return {'backend': fixture.backend, 'ordinary_first': ordinary_first, 'selected_v1_new_terminal': 1,
            'selected_model_invocations': len(model_delta), 'client_reply_lost': True,
            'retry_refused_live_and_unarmed_cold': True, 'fresh_process_same_saved_uuid': True,
            'ordinary_unchanged': True, 'donor_custody_unchanged': True, 'native_exit_observed': True,
            'observed_selected_workers_reaped': len(first_exit.observed_selected_workers),
            'old_and_new_rows': [len(seen_history), len(new_history)]}
