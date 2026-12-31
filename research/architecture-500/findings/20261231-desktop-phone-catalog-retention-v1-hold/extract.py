"""Exact local source extraction only; no compiler or product edits."""
from pathlib import Path
import hashlib,subprocess
D=Path(__file__).resolve().parent
OPT=Path('src/ui/chat/mobile/options.rs')
def check(path,oid):
    assert subprocess.check_output(['git','hash-object',str(path)]).decode().strip()==oid,path
check(D/'before'/OPT,'7eb55f83f184c528fcba0360b0abcb55567d6724')
check(D/'after'/OPT,'9172b3165d765b737e4276fe5130914a23eebbee')
s=D/'source/src/ui/settings/providers/picker.rs';check(s,'4a0d7313009227b35c34402819fcd074e81a7fc4')
s=s.read_text();struct_sort=s[s.index('#[derive(Clone, Default, Deserialize, Serialize, PartialEq)]'):s.index('#[cfg(test)]')]
methods=s[s.index('    pub(in crate::ui) fn sort_by'):s.index('\n}\n\nimpl SettingsView')]
owner='use serde::{Deserialize, Serialize};\nuse std::collections::{BTreeMap, BTreeSet, HashMap};\n'+struct_sort+'\nimpl Picker {\n'+methods+'\n}\n'
owner=owner.replace('pub(in crate::ui)','pub(crate)')
(D/'phase_picker_owner.rs').write_text(owner)
s=D/'source/src/ui/chat/mobile/picker.rs';check(s,'bccd4cbde857cc8c4c4d7b67d3965a9bc4292f7e')
s=s.read_text();policy=s[s.index('#[derive(Default)]'):s.index('    fn from_snapshot(')]
fixture=s[s.index('    #[cfg(test)]\n    pub(super) fn fixture'):s.index('\nstruct Snapshot')].replace('    #[cfg(test)]\n','',1)
(D/'phase_policy.rs').write_text('use super::ProviderPicker;\nuse std::collections::BTreeMap;\nslotmap::new_key_type! { pub struct WindowId; }\n'+policy+fixture+'\n')
# PickerCatalog types are new in c7b0 remote; copy exact DTO declarations
# instead of substituting the old cached remote with an invented ABI.
s=D/'source/crates/remote/src/wire.rs';check(s,'27aeb5cba764b0863903210a464ca96ba629069a')
s=s.read_text();dto=s[s.index('/// A separate editor snapshot'):s.index('pub fn valid_picker_revision')]
(D/'phase_dto.rs').write_text('use serde::{Deserialize,Serialize};\n'+dto)
for a,tree in [('a','before'),('b','after')]:
    s=(D/tree/OPT).read_text()
    body=s[:s.index('impl Chats {')]
    body=body.replace('use super::Chats;\n','').replace('use proteus_remote::{Error, Permit, Setting, SettingChoice};','use proteus_remote::{Error, Setting, SettingChoice};')
    body=body.replace('use proteus_remote::{\n    PickerCatalog, PickerChange, PickerEdit, PickerEffort, PickerModel, PickerProvider,\n};','use crate::dto::{\n    PickerCatalog, PickerChange, PickerEdit, PickerEffort, PickerModel, PickerProvider,\n};')
    body=body.replace('crate::ui::settings::ProviderPicker','crate::ProviderPicker')
    body+='\npub(super) fn prepare(config: &mut ConfigSummary) { '+('let _ = config;' if a=='a' else 'release_routed_legacy_choices(config);')+' }\n'
    body+='''
#[inline(never)]
pub(super) fn project(config: &ConfigSummary, policy: &Policy, mode: &str, edit: Option<&PickerEdit>) -> crate::Projection {
    let menu = Menu::new(config, policy);
    match mode {
        "options" => crate::Projection::Options(menu.settings(), menu.blocked()),
        "providers" => crate::Projection::Providers(menu.catalog(), menu.settings(), menu.blocked()),
        "edit" => {
            let (provider,prefs) = menu.change(edit.unwrap().clone()).unwrap();
            crate::Projection::Edit(provider,prefs)
        }
        _ => panic!("mode"),
    }
}
pub(super) fn catalog(config: &ConfigSummary, policy: &Policy) -> PickerCatalog {
    Menu::new(config, policy).catalog()
}
'''
    (D/f'phase_{a}.rs').write_text(body)
for f in ['phase_picker_owner.rs','phase_policy.rs','phase_dto.rs','phase_a.rs','phase_b.rs']:
    print(hashlib.sha256((D/f).read_bytes()).hexdigest(),f)
