from pathlib import Path
from subprocess import check_output
base=Path('../../restored/desktop-render-current-e427')
def src(f): return check_output(['git','-C',str(base),'show','640c101:'+f],text=True)
def core(f): return Path('../../restored/cargo-home/git/checkouts/proteus-core-7355afd4bdf4a66a/d897559/crates/proteus-contracts/src/'+f).read_text()
def extract(s,start,end): return s[s.index(start):s.index(end,s.index(start))]
m=src('src/transcript/mod.rs')
p=src('src/ui/chat/mobile/projection.rs')
remote=src('crates/remote/src/wire.rs')
wire=core('app_protocol/transcript.rs')
out=extract(wire,'#[derive(Debug, Clone, serde::Serialize, serde::Deserialize)]','/// Zero-based positions')
out+=extract(wire,'/// Older completed rows exist before','/// Direct, completed model calls')
out+=extract(wire,'#[derive(Debug, Clone, serde::Serialize, serde::Deserialize)]\npub struct AppTranscriptMessage','impl AppTranscriptMessage')
out=out.replace('crate::domain::MessageId','uuid::Uuid').replace('crate::domain::ImageRef','serde_json::Value')
out+=extract(m,'#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]','/// What a fold step changed')
out=out.replace('Option<MessageId>','Option<uuid::Uuid>')
out+='impl Entry {\n'+extract(m,'    /// A provider checkpoint','}\n\n#[derive(Clone, PartialEq, Eq, Hash)]')+'}\n'
out+=extract(m,'fn role_of(role:','/// Keep the first identity')
out+=extract(src('src/ui/chat/stamp.rs'),'pub(super) fn compact_receipt','/// The final visible row')
out+=extract(remote,'#[derive(Clone, Copy, Debug, Serialize, Deserialize, PartialEq, Eq)]\n#[serde(deny_unknown_fields)]\npub struct HistoryCursor','/// Poll')
# drop child page partially
out=out[:out.index('#[derive(Clone, Serialize, Deserialize)]\npub struct ChildPage')]
out+=extract(remote,'#[derive(Clone, PartialEq, Serialize, Deserialize)]\npub struct Message','impl Message')
out+=extract(remote,'#[derive(Clone, PartialEq, Serialize, Deserialize)]\n#[serde(rename_all = "snake_case")]\npub enum Role','#[derive(Clone, Serialize, Deserialize)]\n#[serde(tag = "kind"')
out=out.replace('pub enum Role {\n    User,\n    Assistant,\n    /// Provider-visible','pub enum RemoteRole {\n    User,\n    Assistant,\n    /// Provider-visible').replace('pub role: Role,\n    pub text: String','pub role: RemoteRole,\n    pub text: String')
out+=extract(p,'fn readable_text(row:','fn oversized_plain_row')
# exact older_page branch and stale check; discard row_page branch (unreached)
prefix=extract(p,'fn older_page(','    let (page, offers) = row_page(')
prefix=prefix.replace('    if let Some(stop) = cursor.text_end {','    if let Some(stop) = cursor.text_end {')
prefix+='    unreachable!("fixture only exercises prefix cursor")\n}\n'
out+=prefix
part=extract(p,'fn tail<','enum ContextUpdate')
part=part.replace('LocalRole::','Role::').replace('Role::Tool','RemoteRole::Tool')
part=part.replace('Role::User => Role::User','Role::User => RemoteRole::User').replace('Role::Assistant => Role::Assistant','Role::Assistant => RemoteRole::Assistant').replace('Role::System => Role::System','Role::System => RemoteRole::System').replace('Role::Reasoning => Role::Reasoning','Role::Reasoning => RemoteRole::Reasoning')
out+=part
out+=extract(src('src/ui/chat/projection.rs'),'    pub(super) fn excludes','    pub(super) fn mark')
# enclose method
out=out.replace('    pub(super) fn excludes','impl ContextProjection {\n    pub(super) fn excludes')+'}\n'
out+=extract(src('src/ui/chat/history.rs'),'pub(super) fn page_matches','/// A fractional target')
out=out.replace('pub(super)','pub')
# main scaffolding aliases and representative fixtures
Path('src/extracted.rs').write_text(out)
