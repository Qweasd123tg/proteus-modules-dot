"""Pure Desktop preference transfer gate. All settings are invented in RAM."""
import json
import runpy
from collections import Counter
from itertools import product
from pathlib import Path
from unittest.mock import patch

HOME = Path(__file__).resolve().parent if '__file__' in globals() else Path.cwd()
SRC = Path('/fictitious-source/preferences.json')
DST = Path('/fictitious-target/preferences.json')
WINDOW = ('tabs', 'tabs_workspace', 'sessions', 'pinned_projects', 'recent')
PINS = 'pinned_projects'
MAP = [('/source', '/target')]
MISSING = object()
VARIANTS = (MISSING, None, [], ['/source/old'], ['/source/mine', '/other/Проект', '/source/🦋'])

def encode(obj):
    return (json.dumps(obj, ensure_ascii=False, indent=2) + '\n').encode()

def probe(scope):
    before, after = [runpy.run_path(str(HOME / scope / variant / 'scripts/settings-migration.py'))
                     for variant in ('before', 'after')]

    def run(version, data, local=MISSING, op='restore'):
        calls = []
        def read(path):
            assert path == (SRC if op == 'export' else DST), path
            calls.append('read')
            if op == 'export':
                return data
            assert local is not MISSING
            return local
        def exists(path):
            assert path == DST
            calls.append('exists')
            return local is not MISSING
        func = version['_export_data' if op == 'export' else 'relocate']
        with patch.dict(func.__globals__, {'read_settings': read}), patch.object(Path, 'exists', exists):
            try:
                if op == 'export':
                    return func(SRC, SRC, agent=False), calls
                return func(data, '.json', MAP, preferences_at=(None if op == 'other' else DST)), calls
            except (ValueError, AttributeError, TypeError) as ex:
                return (type(ex).__name__, str(ex)), calls

    def incoming(pins, leg, schema, extra):
        root = {}
        if schema:
            root['schema_version'] = 1
        root['show_frame_meter'] = True
        root['visual_configs'] = {'default_config': '/source/Профиль.json', 'bindings': {'/source/a': '/source/b'}}
        if leg:
            root['tabs'] = {'active': 'example'}
            root['tabs_workspace'] = {'workspace': '/source/portable-never'}
            root['recent'] = ['/source/history']
            root['sessions'] = {'example': {'pinned': True}}
        if pins is not MISSING:
            root[PINS] = pins
        if extra:
            root['pin'] = True
            root['future'] = {PINS: ['/source/nested']}
        return root

    def existing(pins, leg, reverse):
        root = {'theme': 'unused'}
        if leg:
            root['recent'] = ['/source/local']
            root['tabs_workspace'] = {'workspace': '/source/local'}
            root['sessions'] = {'codex:local': {'pinned': True}}
        if pins is not MISSING:
            root[PINS] = pins
        if leg:
            root['tabs'] = {'active': 'local'}
        return dict(reversed(tuple(root.items()))) if reverse else root

    c = Counter()
    for pins, leg, schema, extra in product(VARIANTS, range(2), range(2), range(2)):
        src = incoming(pins, leg, schema, extra)
        data = encode(src)
        portable = {k: v for k, v in src.items() if k not in WINDOW}
        moved = json.loads(encode(portable).replace(b'/source/', b'/target/'))
        first = run(before, data, op='export')
        fixed = run(after, data, op='export')
        assert first[1] == fixed[1] == ['read']
        assert fixed[0] == encode(portable)
        assert first[0] == encode({k: v for k, v in src.items() if k not in WINDOW or k == PINS})
        c['export'] += 1
        c['export_removed_present_field'] += first != fixed
        assert run(before, data, op='other') == run(after, data, op='other') == (data.replace(b'/source/', b'/target/'), [])
        c['non_preferences'] += 1
        for local in [MISSING, {}] + [existing(p, active, rev) for p, active, rev in product(VARIANTS, range(2), range(2))]:
            raw = MISSING if local is MISSING else encode(local)
            old, new = (run(v, data, raw) for v in [before, after])
            assert old[1] == new[1] == (['exists'] if raw is MISSING else ['exists', 'read'])
            wanted = moved.copy()
            wanted.update((k, val) for k, val in ({} if raw is MISSING else local).items() if k in WINDOW)
            assert new[0] == encode(wanted)
            assert run(after, fixed[0], raw) == new
            assert run(after, data, new[0])[0] == new[0]
            # Apart from this one local field the previous result is identical.
            old_doc = json.loads(old[0])
            if pins is MISSING:
                assert PINS not in old_doc
            else:
                assert old_doc[PINS] == json.loads(encode(pins).replace(b'/source/', b'/target/'))
            old_doc.pop(PINS, None)
            wanted.pop(PINS, None)
            assert encode(old_doc) == encode(wanted)
            c['restore'] += 1
            c['restore_different'] += old != new
            c['no_pins_exact'] += pins is MISSING and (local is MISSING or PINS not in local)
            if pins is MISSING and (local is MISSING or PINS not in local):
                assert old == new
    malformed = [b'{', b'null', b'[]', b'{"schema_version":false}', b'{"schema_version":2}',
                 b'{"schema_version":1.0}', b'{"schema_version":null}', b'\xef\xbb\xbf{}']
    for bad in malformed:
        for data, local in ((bad, encode({PINS: ['/source/target']})),
                            (encode({PINS: ['/source/sample']}), bad), (bad, bad)):
            old, new = (run(v, data, local) for v in (before, after))
            if data != bad and bad.startswith(b'\xef\xbb\xbf'):
                # json.loads(bytes) auto-detects BOM on local reads; archive UTF-8 text does not.
                assert new[0] == encode({}) and old[0] == encode({PINS: ['/target/sample']})
                assert new[1] == old[1] == ['exists', 'read']
                c['local_bom_accepted'] += 1
                continue
            assert isinstance(new[0], tuple) and old == new, (bad, old, new)
            c['restore_refusals'] += 1
        old, new = (run(v, bad, op='export') for v in (before, after))
        assert isinstance(new[0], tuple) and old == new
        c['export_refusals'] += 1
    for doc in ({'/source/k': 'A', '/target/k': 'B'}, {PINS: {'/source/k': 'A', '/target/k': 'B'}}):
        old, new = (run(v, encode(doc)) for v in (before, after))
        assert isinstance(new[0], tuple) and old == new and not old[1]
        c['preflight_collision'] += 1
    print(scope, dict(c))
for scope in ('clean', 'stack'):
    probe(scope)
