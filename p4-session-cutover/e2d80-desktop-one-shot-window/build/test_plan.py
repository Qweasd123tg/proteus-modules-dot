import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest

script=Path(__file__).with_name('build-plan.py')
spec=importlib.util.spec_from_file_location('e80build',script)
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

class Plan(unittest.TestCase):
    def test_emits_four_exact_pins_and_checks_profile_no_real_cargo(self):
        with tempfile.TemporaryDirectory(prefix='proteus-e2d56-') as raw:
            root=Path(raw)
            checkout=root/'checkout'
            checkout.mkdir()
            def git(*a):
                return subprocess.check_output(['git','-C',str(checkout),*a], text=True,
                    env={**os.environ,'GIT_AUTHOR_NAME':'Fixture','GIT_AUTHOR_EMAIL':'fixture@example.invalid',
                         'GIT_COMMITTER_NAME':'Fixture','GIT_COMMITTER_EMAIL':'fixture@example.invalid'}).strip()
            git('init','-q','--template=')
            source=checkout/'main.rs'
            source.write_text('old\n')
            git('add','main.rs'); git('commit','-qm','base')
            base=git('rev-parse','HEAD')
            source.write_text('new\n')
            pins={'desktop_base':base,'affected_tree':'dummy','blobs':{'main.rs':git('hash-object','main.rs')}}
            prof=root/'jsonl/config/profile.json'
            prof.parent.mkdir(parents=True)
            prof.write_text('{}')
            stamp='20261207T130000Z-1'
            core=root/'runtime/releases'/stamp/'proteus'
            worker=core.parent/'bin/proteus-session-storage-module'
            worker.parent.mkdir(parents=True)
            core.write_bytes(b'fixture core')
            worker.write_bytes(b'fixture worker')
            manifest=root/'manifest.json'
            manifest.write_text(json.dumps({'version':1,'backend':'jsonl','release_stamp':stamp,
                'core_sha256':sha(core),'profile_sha256':sha(prof),'write_target':{'alias_relative':'fixture'}}))
            target=root/'isolated-target'; target.mkdir()
            args=SimpleNamespace(checkout=checkout,fixture=root,target_dir=target,
                manifest_sha256=sha(manifest),profile_sha256=sha(prof),worker_sha256=sha(worker))
            found=m.plan(args,pins)
            self.assertEqual(found['argv'][:3],['cargo','+1.100.0','build'])
            self.assertIn('--offline',found['argv'])
            self.assertEqual(found['env']['PROTEUS_E80_WRITE_MANIFEST_SHA256'],args.manifest_sha256)
            self.assertEqual(found['env']['PROTEUS_E78_FIXTURE_MANIFEST_SHA256'],args.manifest_sha256)
            self.assertEqual(found['env']['PROTEUS_E79_CLOSED_PROFILE_SHA256'],args.profile_sha256)
            self.assertEqual(found['env']['PROTEUS_E79_STORAGE_SHA256'],args.worker_sha256)
            prof.write_text('changed')
            with self.assertRaisesRegex(ValueError,'fixture identity differs'):
                m.plan(args,pins)
            source.write_text('unexpected source')
            with self.assertRaisesRegex(ValueError,'exact Desktop source differs'):
                m.plan(args,pins)

if __name__=='__main__':
    unittest.main(verbosity=2)
