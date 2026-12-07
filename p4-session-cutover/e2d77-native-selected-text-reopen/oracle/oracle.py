"""E76 independent policy/receipt checks; no Core runner or product feature."""
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
from uuid import UUID


def need(ok, message):
    if not ok:
        raise AssertionError(message)


@dataclass(frozen=True)
class Target:
    path: Path
    uuid: str

    def __post_init__(self):
        need(self.path.is_absolute() and self.path != Path('/') and str(UUID(self.uuid)) == self.uuid
             and UUID(self.uuid).int > 0, 'requires bounded exact synthetic path and saved UUID')


def as_text(row):
    return ''.join(part.get('payload', {}).get('Text', {}).get('text', '') for part in row['parts'])


def digest(value):
    return hashlib.sha256(value).hexdigest()


def committed_literal(receive):
    """Parse E63 actual on-disk terminal bytes, not Core's live HTTP result."""
    current, _, records, _, _, _ = receive
    _, physical_id, raw = records[-1]
    # Receiver frame header: previous rev[8], new rev[8], proof digest[32].
    envelope = raw[48:]
    need(digest(envelope) == current['body_sha256'] and raw[16:48].hex() == current['record_sha256'],
         'outer physical receipt differs from actual record bytes')
    encoded = envelope.decode('utf-8')
    prefix = '{"body":'
    need(encoded.startswith(prefix), 'deployed V1 literal envelope shape changed')
    body, end = json.JSONDecoder().raw_decode(encoded, len(prefix))
    inner_sha = digest(encoded[len(prefix):end].encode())
    need(encoded[end:] == ',"body_sha256":"' + inner_sha + '"}', 'inner terminal literal digest changed')
    need(body['binding']['operation_id'] == physical_id == current['owner']['terminal_operation_id']
         and body['binding']['opened_record_id'] == current['owner']['opened_id']
         and body['binding']['attribution']['execution_id'] == current['owner']['execution_id'],
         'terminal body attribution differs from the physical receiver receipt')
    return body


def one_terminal(old, new, old_history, next_history, marker):
    """E63::durable must have already re-derived each physical receipt digest."""
    previous = old[0]['current']
    succ = new[0]['current']
    need(succ == {'session_seq': previous['session_seq'] + 1,
                  'history_revision': previous['history_revision'] + 1}
         and new[0]['predecessor'] == previous and new[1] == old[1]
         and new[2][:-1] == old[2] and new[3][:-1] == old[3]
         and new[4][:len(old[4])] == old[4], 'selected did not append exactly one terminal to exact prior rows')
    need(next_history[:len(old_history)] == old_history and len(next_history) == len(old_history) + 2,
         'selected confirmed snapshot replaced, reordered, or duplicated earlier history')
    a, b = next_history[-2:]
    need(a['role'] == 'User' and b['role'] == 'Assistant' and as_text(a) == marker
         and as_text(b).startswith('Fake final answer.'), 'selected real model result is not the exact new pair')
    ids = [msg['id'] for msg in next_history]
    parts = [part['part_id'] for msg in next_history for part in msg['parts']]
    need(len(ids) == len(set(ids)) and len(parts) == len(set(parts)), 'duplicated message or part ids')
    body = committed_literal(new)
    need(type(body['version']) is int and body['version'] == 1
         and body['history'] == {'kind': 'append', 'messages': [a, b]}
         and body['expected'] == previous, 'terminal is not V1 Append of the independently shown pair')
    return succ


def parse_reply(status, data, rid, *, positive):
    need(status == 200 and isinstance(data, dict) and data.get('type') == 'response'
         and data.get('id') == rid and data.get('ok') is positive, 'uncorrelated or wrong command result')
    if positive:
        need(data.get('error') is None, 'success had an error')
        return data.get('output')
    need(isinstance(data.get('error'), str) and data['error'] and data.get('output') is None,
         'negative command was not deliberately refused')
    return data['error']


@dataclass(frozen=True)
class ProcessIdentity:
    pid: int
    start_ticks: int
    actual_binary: Path

    @staticmethod
    def ticks(pid):
        base = Path('/proc') / str(pid)
        # /proc/<pid>/stat field 2 is parenthesized comm and may contain spaces/parentheses.
        stat = (base / 'stat').read_text().rsplit(')', 1)[1].split()
        return int(stat[19])

    @classmethod
    def read(cls, pid):
        return cls(pid, cls.ticks(pid), (Path('/proc') / str(pid) / 'exe').resolve(strict=True))

    def retired(self):
        try:
            return self.ticks(self.pid) != self.start_ticks
        except FileNotFoundError:
            return True


@dataclass(frozen=True)
class ExitProof:
    core: ProcessIdentity
    stock_workers: tuple[ProcessIdentity, ...]
    observed_selected_workers: tuple[ProcessIdentity, ...]
    status: int
    no_signal: bool

    def check(self):
        need(self.status == 0 and self.no_signal and self.stock_workers,
             'native exit proof requires an actual Core wait and genuine ordinary worker')
        need(all(proc.retired() for proc in (self.core, *self.stock_workers, *self.observed_selected_workers)),
             'old process image is still live when the cold owner would start')
