"""Reuse existing E65/E67 pinned seeds and the verified E75 synthetic tap."""
import hashlib
import json
from pathlib import Path

from driver import Fixture
from oracle import Target, need

E75 = Path(__file__).resolve().parents[1] / 'pr11e2e75-model-tap/witness.py'
E75_SHA = 'ee2ed4e824061bafdd161aa3ce12c72c487177aef3e8b7fac4e427569fa74609'
MODEL_CANARIES = frozenset(f'e76-{kind}-{backend}-{order}'
                           for kind in ('selected', 'refused')
                           for backend in ('jsonl', 'sqlite') for order in (0, 1))


def seed_adapter(e67, e63, up, lane, *, baseline_ordinary, tap):
    work, cfg, _, saved, selected_id = lane['group']
    sibling, ordinary_id, _ = lane['neighbor']
    def protected():
        root = cfg.parent
        stock = e67.snapshot_neighbor(up, sibling, lane['backend'])
        prefs = [*(root / 'model-selections').glob('*.json'),
                 *(root / 'sessions').rglob('model-selection.json')]
        inventory = frozenset(str(path.relative_to(root)) for path in (root / 'sessions').rglob('session.json'))
        custody = frozenset(path.name for path in lane['custody'].iterdir())
        # Exclude only the expected advancing Control and receiver bytes.
        # The receiver() callback independently verifies them after every step.
        return (tuple((str(path), up.sha(path)) for path in sorted(lane['files'])),
                up.sha(lane['publication']), stock, tuple((str(path), up.sha(path)) for path in sorted(prefs)),
                inventory, custody)
    return Fixture(lane['backend'], Target(saved, selected_id), Target(sibling, ordinary_id), work,
                   lane['visible'], baseline_ordinary,
                   lambda seq: e67.durable(e63, up, lane, seq), protected, lambda: model_rows(tap))


def install_reference_tap(root, reference, reference_sha):
    """Create only within the owner's already allocated E65 synthetic root.

    E75 template itself is content-pinned and copies real stdin to an exact
    existing reference binary. The finite E76 canary vocabulary is the only
    change. Do this before synthetic profile creation/custody stamping.
    """
    need(root.parent == Path('/tmp') and root.name.startswith('proteus-e2d56-')
         and root.resolve(strict=True) == root, 'not a disposable E65 seed root')
    source = E75.read_bytes()
    need(hashlib.sha256(source).hexdigest() == E75_SHA, 'exact E75 relay source changed')
    wrapper = root / 'e76-probe-model'
    tap = root / 'e76-model-invocations.jsonl'
    tap.touch(mode=0o600, exist_ok=False)
    args = (str(reference), reference_sha, str(tap))
    trailer = (f'\nif __name__ == "__main__":\n'
               f'    MODEL_MARKERS = frozenset({sorted(MODEL_CANARIES)!r})\n'
               f'    raise SystemExit(relay(*{args!r}))\n').encode()
    with wrapper.open('xb') as dest:
        dest.write(b'#!/usr/bin/python3 -I\n' + source + trailer)
    wrapper.chmod(0o700)
    return wrapper, tap


def model_rows(tap):
    with tap.open('rb') as source:
        raw = source.read((1 << 20) + 1)
    need(len(raw) <= 1 << 20 and (not raw or raw.endswith(b'\n')), 'invalid synthetic tap framing')
    rows = tuple(tuple(json.loads(line)['labels']) for line in raw.splitlines())
    need(all(set(row) <= MODEL_CANARIES for row in rows), 'model tap contains unexpected labels')
    return rows
