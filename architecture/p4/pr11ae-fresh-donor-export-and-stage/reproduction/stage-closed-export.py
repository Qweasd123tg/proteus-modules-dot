"""Stage a pinned fresh compatibility export from a closed synthetic donor.

Read/verify the two native export copies and the original only; send only
a detached local copy of the verified export to the stage subprocess.
Not activation, not a live writer, not a session cutover.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess as sp
import tempfile
from uuid import NAMESPACE_URL, UUID, uuid5

root = Path(__file__).resolve().parent
recovery = root.parent
capture = recovery / 'pr11ae-capture'
export_root = recovery / 'pr11ae-export'
BIN = root / 'target/debug/examples/pr10g-stage'
SCOPE = str(uuid5(NAMESPACE_URL, 'urn:proteus:private-fixture:pr11ae:scope'))
DEST = str(uuid5(NAMESPACE_URL, 'urn:proteus:private-fixture:pr11ae:fresh-destination-incarnation'))
LIMIT = 16 << 20
DIGEST = re.compile(r'[0123456789abcdef]{64}')


def require(test, what):
    if not test:
        raise ValueError(what)


def file_bytes(path):
    require(path == path.resolve(strict=True), 'cannot follow any link')
    s = path.lstat()
    require(stat.S_ISREG(s.st_mode) and s.st_size <= LIMIT, 'not bounded regular file')
    return path.read_bytes()


def raw(data):
    return hashlib.sha256(data).hexdigest()


def sha(path):
    return raw(file_bytes(path))


def executable_sha(path):
    require(path == path.resolve(strict=True) and stat.S_ISREG(path.lstat().st_mode)
            and path.stat().st_size <= 256 << 20, 'stage executable not a bounded regular file')
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def etag(x):
    return raw(json.dumps(x, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode())


def no_duplicates(pairs):
    v = {}
    for k, x in pairs:
        require(k not in v, 'duplicate JSON object key')
        v[k] = x
    return v


def decode(b):
    return json.loads(b, object_pairs_hook=no_duplicates)


def inventory(d):
    require(d.resolve(strict=True) == d and d.is_dir(), 'expected canonical stand directory')
    inv = {}
    for p in sorted(d.rglob('*')):
        s = p.lstat()
        require(stat.S_ISDIR(s.st_mode) or stat.S_ISREG(s.st_mode), 'links or special files forbidden in synthetic donor')
        inv[p.relative_to(d).as_posix()] = None if stat.S_ISDIR(s.st_mode) else sha(p)
    return inv


def uuid(text):
    require(str(UUID(text)) == text and UUID(text).int != 0, 'expected canonical non-null UUID')
    return text


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--donor', required=True, type=Path)
parser.add_argument('--export-receipt', required=True, type=Path)
parser.add_argument('--export-sha', required=True)
parser.add_argument('--execute-stage', action='store_true')
args = parser.parse_args()
donor, receipt_p = args.donor, args.export_receipt
require(donor.parent == capture and len(donor.name)>0 and donor.stat().st_mode & 0o077 == 0,
        'donor must be a stand-owned native fixture, not a production session')
run = receipt_p.parent
require(run.parent == export_root and run.name.startswith('execution-') and receipt_p.name == 'export-receipt.json',
        'need the exact two-pass native export receipt')
receipt_bytes = file_bytes(receipt_p)
receipt = decode(receipt_bytes)
p1, p2 = run/'pass-1', run/'pass-2'
src_p = p1/'export.json'
require(receipt['export'] == str(src_p) and receipt['pass_count'] == 2 and receipt['canonical_source_and_copies_unchanged'] is True,
        'not a qualified exact two-pass output')
export_bytes = file_bytes(src_p)
require(DIGEST.fullmatch(args.export_sha) and raw(export_bytes) == args.export_sha == receipt['export_sha256'] == sha(p2/'export.json'),
        'two exports and independently pinned digest must coincide')
require(sha(p1/'preflight.json') == sha(p2/'preflight.json') == receipt['preflight_sha256'], 'native export reports differ')
archives = (donor, p1/'donor', p2/'donor')
prior = [inventory(d) for d in archives]
require(prior[0] == prior[1] == prior[2] and etag(prior[0]) == receipt['source_inventory_sha256'],
        'canonical source and private export copies must match the pinned inventory')
seed_p = donor/'resume-receipt.json'
seed = decode(file_bytes(seed_p))
require(seed['type'] == 'ordinary-synthetic-resume-v1' and seed['format'] == 'jsonl' and seed['model_requests'] == 0
        and seed['interrupted_turns'] == 0 and sha(seed_p) == receipt['source_seed_receipt_sha256'],
        'source is not the newly captured closed ordinary synthetic JSONL fixture')
slot, journal = Path(seed['slot']), Path(seed['journal'])
require(not slot.is_absolute() and '..' not in slot.parts and re.fullmatch(r'[0-9]{10}', slot.name)
        and journal == slot/'journal.jsonl' and sha(donor/journal) == receipt['source_journal_sha256'],
        'journal path or digest differs')
control = decode(file_bytes(donor/slot.parent/f'.{slot.name}.storage-control.json'))
source = decode(export_bytes)
m, rows = source['manifest'], source['rows']
session = uuid(m['session_id'])
require(len({uuid(SCOPE), uuid(DEST), session}) == 3 and DEST not in [control['generation'], control.get('incarnation')],
        'fixture destination must use a fresh incarnation')
require(source['ordered_projection_version'] == 1 and source['compatibility_archive_version'] == 1
        and m['legacy_records_included'] is True and m['complete_session'] is False,
        'expected real versioned partial compatibility export')
require(m['session_id'] == seed['session']['session_id'] == receipt['session_id']
        and seed['revision'] == receipt['source_rev']
        and m['source_history_revision'] == seed['revision']['history_revision']
        and m['source_last_seq'] == seed['revision']['session_seq']
        and len(rows) == receipt['rows'] == m['row_count'] == m['source_last_seq'] > 0,
        'different source, revision or cutoff')
require([r['session_seq'] for r in rows] == list(range(1, len(rows)+1))
        and all(r['session_id'] == session and etag(r['legacy_record']) == r['source_record_sha256'] for r in rows)
        and etag(rows) == m['ordered_rows_sha256'],
        'ordered source record digest or attribution differs')

if not args.execute_stage:
    print(json.dumps({'stage_executed':False, 'export_sha256':args.export_sha,
                      'verified_source_rows':len(rows), 'scope':SCOPE, 'dest_incarnation':DEST}))
    raise SystemExit

proof = json.loads((root/'native-build.json').read_bytes())
pin = proof['binaries']['pr10g-stage']
require(proof['status'] == 0 and pin['path'] == str(BIN) and executable_sha(BIN) == pin['sha256'],
        'expected just-built stage executable')
os.umask(0o077)
work = Path(tempfile.mkdtemp(prefix='stage-', dir=root))
stage_dir = work/'physical'; stage_dir.mkdir(mode=0o700)
db = stage_dir/'staged.sqlite'
external = work/'stage-receipt.json'
detached = work/'pinned-export.json'
with detached.open('xb') as f:
    f.write(export_bytes)
    f.flush()
    os.fsync(f.fileno())
detached.chmod(0o400)
require(sha(detached) == args.export_sha, 'detached bytes changed')

env = dict(PATH='/usr/bin:/bin', HOME=str(work), LANG='C.UTF-8', TMPDIR=str(work))
def stage(name, *v):
    o = sp.run([BIN, name, *v], cwd=work, env=env, capture_output=True, timeout=45, check=False)
    (work/f'{name}.stdout.json').write_bytes(o.stdout)
    (work/f'{name}.stderr.log').write_bytes(o.stderr)
    require(o.returncode == 0, f'native stage {name} failed: inspect isolated log')
    return decode(o.stdout)


try:
    emitted = stage('write', db, SCOPE, session, DEST, args.export_sha, detached, external)
    ext = decode(file_bytes(external))
    m_import = dict(m, pinned_export_file_sha256=args.export_sha)
    require(emitted == ext and ext['scope'] == SCOPE and ext['log_id'] == session and ext['incarnation'] == DEST
            and ext['source_manifest'] == m_import and ext['export_file_sha256'] == args.export_sha
            and ext['rows'] == len(rows) and DIGEST.fullmatch(ext['seal_sha256']),
            'new external receipt differs from pinned input or written stage')
    physical = file_bytes(db)
    external_sha = sha(external)
    require(physical.startswith(b'SQLite format 3\0') and list(stage_dir.iterdir()) == [db], 'not a standalone SQLite artifact')
    checked = stage('verify', db, external)
    require(checked == {'verified': True, 'rows': len(rows), 'seal_sha256': ext['seal_sha256'],
                        'last_selected_source_seq': m['source_last_seq'], 'complete_session': False},
            'new native read-only verify did not confirm cutoff/seal')
    reconstructed = stage('extract', db, external)
    require(reconstructed == {'manifest': m_import, 'rows': rows}, 'cold verified rows differ from real exported rows')
    require(file_bytes(db) == physical and list(stage_dir.iterdir()) == [db] and sha(external) == external_sha,
            'stage VERIFY/EXTRACT mutated physical DB or receipt')
finally:
    require([inventory(d) for d in archives] == prior and sha(src_p) == sha(p2/'export.json') == sha(detached) == args.export_sha
            and file_bytes(receipt_p) == receipt_bytes, 'source or export changed during stage')
    require(executable_sha(BIN) == pin['sha256'], 'stage executable changed')

summary = dict(stage_executed=True, activated=False, physical_sqlite_sha256=raw(physical),
               physical_sqlite_bytes=len(physical), physical_has_sidecars=False,
               external_receipt_sha256=external_sha, export_sha256=args.export_sha,
               source_inventory_sha256=receipt['source_inventory_sha256'],
               source_and_export_copies_unchanged=True, native_verify_extract_rows_exact=len(rows),
               last_source_seq=m['source_last_seq'], source_history_revision=m['source_history_revision'],
               complete_session=False, scope=SCOPE, dest_incarnation=DEST,
               seal_sha256=ext['seal_sha256'], stage_binary_sha256=pin['sha256'])
(work/'stage-result.json').write_text(json.dumps(summary, indent=2)+'\n')
print(work/'stage-result.json')
