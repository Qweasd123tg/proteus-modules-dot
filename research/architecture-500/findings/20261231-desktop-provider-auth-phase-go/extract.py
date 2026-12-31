"""Extract only the exact private ownership handoff in an isolated fixture."""
from pathlib import Path
import subprocess,hashlib
D=Path(__file__).resolve().parent
REL='src/ui/settings/provider_auth.rs'
before=D/'before'/REL;after=D/'after'/REL
assert subprocess.check_output(['git','hash-object',str(before)]).decode().strip()=='5e072e1008ea32cb033dcac6676d5f8dbef722ca'
assert subprocess.check_output(['git','hash-object',str(after)]).decode().strip()=='da682eccd8bfef3be68752438d77cc9f57974e45'
old=before.read_text(); assert 'let Some(snapshot) = self.snapshot().cloned() else {' in old
s=after.read_text();a=s.index('/// Immutable inputs for one background provider status probe.');b=s.index('#[derive(Default)]\npub(super) struct State',a)
(D/'probe_input.rs').write_text(s[a:b])
print(hashlib.sha256((D/'probe_input.rs').read_bytes()).hexdigest())
