"""Generate exact source-linked phase modules only. No compiler or application edits."""
from pathlib import Path
import hashlib, subprocess
D=Path(__file__).resolve().parent
B=D/'before'; A=D/'after'
OPT=Path('src/ui/chat/mobile/options.rs')
assert subprocess.check_output(['git','hash-object',str(B/OPT)]).decode().strip()=='7eb55f83f184c528fcba0360b0abcb55567d6724'
assert subprocess.check_output(['git','hash-object',str(A/OPT)]).decode().strip()=='af1159129eddcd26d09a7cdce31ed70c0b888946'
# The same slotmap key macro as GPUI's WindowId, used only for the untouched
# Policy field layout; no actual GPUI bridge or window is present in this fixture.
# Copy the real Picker field declaration, sorting implementation and sort method.
s=(B/'src/ui/settings/providers/picker.rs').read_text()
assert subprocess.check_output(['git','hash-object',str(B/'src/ui/settings/providers/picker.rs')]).decode().strip()=='4a0d7313009227b35c34402819fcd074e81a7fc4'
struct_sort=s[s.index('#[derive(Clone, Default, Deserialize, Serialize, PartialEq)]'):s.index('#[cfg(test)]')]
methods=s[s.index('    pub(in crate::ui) fn sort_by'):s.index('\n}\n\nimpl SettingsView')]
owner='use serde::{Deserialize, Serialize};\nuse std::collections::{BTreeMap, BTreeSet, HashMap};\n'+struct_sort+'\nimpl Picker {\n'+methods+'\n}\n'
owner=owner.replace('pub(in crate::ui)','pub(crate)')
(D/'phase_picker_owner.rs').write_text(owner)
s=(B/'src/ui/chat/mobile/picker.rs').read_text()
assert subprocess.check_output(['git','hash-object',str(B/'src/ui/chat/mobile/picker.rs')]).decode().strip()=='bccd4cbde857cc8c4c4d7b67d3965a9bc4292f7e'
policy=s[s.index('#[derive(Default)]'):s.index('    fn from_snapshot(')]
fixture=s[s.index('    #[cfg(test)]\n    pub(super) fn fixture'):s.index('\nstruct Snapshot')].replace('    #[cfg(test)]\n','',1)
(D/'phase_policy.rs').write_text('use super::ProviderPicker;\nuse std::collections::BTreeMap;\nslotmap::new_key_type! { pub struct WindowId; }\n'+policy+fixture+'\n')
for v,tree in [('a',B),('b',A)]:
    src=(tree/OPT).read_text()
    body=src[:src.index('    fn catalog(&self)')]+'}\n\n'
    suffix_start=src.index('fn select<') if v=='a' else src.index('// Effort choices are owned')
    body+=src[suffix_start:src.index('impl Chats {')]
    # Only irrelevant imports and unmeasured catalog/change/worker functions are excluded.
    body=body.replace('use super::Chats;\n','').replace('use proteus_remote::{Error, Permit, Setting, SettingChoice};','use proteus_remote::{Error, Setting, SettingChoice};').replace('use proteus_remote::{\n    PickerCatalog, PickerChange, PickerEdit, PickerEffort, PickerModel, PickerProvider,\n};\n','')
    expr='Menu::new(config, policy).update(id.to_owned(), value.to_owned())' if v=='a' else 'update_option(config, policy, id.to_owned(), value.to_owned())'
    body+='\n#[inline(never)]\npub(super) fn bench_update(config: &ConfigSummary, policy: &Policy, id: &str, value: &str) -> Result<SessionSettingUpdate, Error> {\n    '+expr+'\n}\n'
    body+='\n#[inline(never)]\npub(super) fn bench_settings(config: &ConfigSummary, policy: &Policy) -> Vec<Setting> {\n    Menu::new(config, policy).settings()\n}\n'
    (D/f'phase_{v}.rs').write_text(body)
for f in ['phase_picker_owner.rs','phase_policy.rs','phase_a.rs','phase_b.rs']:
    print(hashlib.sha256((D/f).read_bytes()).hexdigest(), f)
