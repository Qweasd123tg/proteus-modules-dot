#![allow(dead_code,unused_imports)]
pub use proteus_contracts::{contracts,domain,model_standard};
pub(crate) mod core {
mod lab_io {
    use super::*;
    use proteus_contracts::{domain::*,model_standard::*};
    use anyhow::Result;
    use std::io::BufRead;
    pub(crate) struct JournalReadSnapshot(pub std::path::PathBuf);
    pub(crate) enum StagedRenderRecord{Journal(JournalRecord), Text(StagedTextAppend)}
    pub(crate) struct StagedTextAppend{pub timestamp_ms:i64,pub rows:Vec<StagedTextRow>}
    pub(crate) struct StagedTextRow{pub id:MessageId,pub role:MessageRole,pub phase:Option<MessagePhase>,pub part_id:PartId,pub scope:PartScope,pub text:String}
    impl StagedTextAppend{pub(crate) fn into_rows(self)->impl ExactSizeIterator<Item=StagedTextRow>{self.rows.into_iter()}}
    impl JournalReadSnapshot{
        pub(crate) fn take_staged_causal_roots(&mut self)->Option<(std::collections::HashMap<TurnId,ThreadId>,bool)>{None}
        pub(crate) fn staged_text_append_rows(&self)->Option<usize>{None}
        pub(crate) fn scan_display(&mut self,mut visit:impl FnMut(JournalRecord)->Result<()>)->Result<()> {
            let mut file=std::io::BufReader::with_capacity(65536,std::fs::File::open(&self.0)?);let mut buf=Vec::new();
            loop {buf.clear();if file.read_until(b'\n',&mut buf)?==0{break;} visit(serde_json::from_slice(&buf)?)?;}Ok(())
        }
        pub(crate) fn scan_display_capturing_prefix(&mut self,mut visit:impl FnMut(StagedRenderRecord)->Result<()>)->Result<()>{self.scan_display(|r|visit(StagedRenderRecord::Journal(r)))}
        pub(crate) fn scan_display_witnessing_large_tool_results(&mut self,visit:impl FnMut(JournalRecord)->Result<()>)->Result<()>{self.scan_display(visit)}
        pub(crate) fn scan_display_skipping_witnessed_tool_results(&mut self,visit:impl FnMut(JournalRecord)->Result<()>)->Result<()>{self.scan_display(visit)}
    }
}
pub(crate) use lab_io::*;
 pub use proteus_contracts::storage::journal::*;
 pub(crate) mod session_store { pub(crate) mod remote {
  pub mod plain_history;
  pub mod view { pub use proteus_session_semantics::session_preview::TextPreview; pub(crate) mod text_rows; pub(crate) use text_rows::*; }
 }}
 pub(crate) use session_store::remote::view::text_rows::*;
}
mod app_server { pub(crate) mod transcript; }
fn main(){app_server::transcript::journal::source::run();}
