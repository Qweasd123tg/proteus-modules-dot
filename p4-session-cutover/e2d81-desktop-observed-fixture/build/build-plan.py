"""Read-only build-plan emitter for the exact P4 synthetic Desktop candidate."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess


def check(ok, message):
    if not ok:
        raise ValueError(message)


def hex_sha(value):
    return re.fullmatch(r'[0-9a-f]{64}', value) is not None


def canonical(path):
    check(path.is_absolute() and path.resolve(strict=True) == path, f'noncanonical path: {path}')
    return path


def read_pinned(path, expected, maximum, contents=False):
    check(hex_sha(expected), 'expected an independently verified SHA-256')
    canonical(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    with os.fdopen(fd, 'rb') as f:
        st = os.fstat(f.fileno())
        check(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and st.st_uid == os.getuid()
              and not st.st_mode & 0o022 and 0 < st.st_size <= maximum,
              f'not a closed standalone fixture file: {path.name}')
        if contents:
            data = f.read(maximum + 1)
            digest = hashlib.sha256(data).hexdigest()
            check(len(data) == st.st_size, 'fixture manifest changed while reading')
        else:
            data = None
            digest = hashlib.file_digest(f, 'sha256').hexdigest()
        check(digest == expected, f'fixture identity differs: {path.name}')
        return data


def verify_tree(checkout, pins):
    canonical(checkout)

    def git(*args):
        return subprocess.check_output(['git', '-C', str(checkout), *args], text=True)

    check(git('rev-parse', 'HEAD').strip() == pins['desktop_base'], 'wrong Desktop base')
    wanted = pins['blobs']
    paths = set(git('status', '--porcelain=v1', '-z', '--untracked-files=all').split('\0')) - {''}
    check(all(line[:2] in (' M', 'M ', '??', 'A ') for line in paths), 'unexpected checkout state')
    check({line[3:] for line in paths} == set(wanted), 'not an otherwise clean E80 patch worktree')
    for rel, digest in wanted.items():
        p = checkout / rel
        check(canonical(p).is_file() and git('hash-object', '--no-filters', str(p)).strip() == digest,
              f'exact Desktop source differs: {rel}')


def plan(args, pins):
    verify_tree(args.checkout, pins)
    root = canonical(args.fixture)
    st = root.stat()
    check(root.parent == Path('/tmp') and re.fullmatch(r'proteus-e2d56-[A-Za-z0-9]+', root.name)
          and stat.S_ISDIR(st.st_mode) and stat.S_IMODE(st.st_mode) == 0o700
          and st.st_uid == os.getuid(), 'expected the original private synthetic root')
    manifest = json.loads(read_pinned(root/'manifest.json', args.manifest_sha256, 65536, contents=True))
    check(manifest.get('version') == 1 and manifest.get('backend') in {'jsonl','sqlite'}
          and isinstance(manifest.get('release_stamp'), str)
          and re.fullmatch(r'[0-9]{8}T[0-9]{6}Z-[0-9]+', manifest['release_stamp'])
          and isinstance(manifest.get('write_target'), dict), 'not the staged E80 manifest')
    check(manifest['profile_sha256'] == args.profile_sha256, 'profile is not the independently checked one')
    profile = root/manifest['backend']/'config/profile.json'
    release = root/'runtime/releases'/manifest['release_stamp']
    read_pinned(profile, args.profile_sha256, 1<<20)
    read_pinned(release/'proteus', manifest['core_sha256'], 512<<20)
    read_pinned(release/'bin/proteus-session-storage-module', args.worker_sha256, 512<<20)
    target = canonical(args.target_dir)
    check(target.is_dir() and not (target == args.checkout or target.is_relative_to(args.checkout)),
          'use a separate build target directory')
    return {'cwd':str(args.checkout),'desktop_affected_tree':pins['affected_tree'],
            'argv':['cargo','+1.100.0','build','--locked','--offline','--no-default-features',
                    '--features','internal-synthetic-paired','-p','proteus-native','--bin','proteus-native','--jobs','2'],
            'env':{'CARGO_TARGET_DIR':str(target),'CARGO_NET_OFFLINE':'true','PROTEUS_E78_FIXTURE_MANIFEST_SHA256':args.manifest_sha256,
                   'PROTEUS_E80_WRITE_MANIFEST_SHA256':args.manifest_sha256,
                   'PROTEUS_E79_CLOSED_PROFILE_SHA256':args.profile_sha256,
                   'PROTEUS_E79_STORAGE_SHA256':args.worker_sha256}}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('checkout','fixture','target-dir'):
        p.add_argument('--'+name, type=Path, required=True)
    for name in ('manifest-sha256','profile-sha256','worker-sha256'):
        p.add_argument('--'+name, required=True)
    args = p.parse_args()
    pins = json.loads(Path(__file__).with_name('desktop-source-pins.json').read_text())
    print(json.dumps(plan(args, pins), indent=2))


if __name__ == '__main__':
    main()
