#![allow(dead_code, unreachable_patterns)]
extern crate self as proteus_model_contracts;
extern crate self as proteus_kernel_contracts;
extern crate self as proteus_contracts;
extern crate self as app_protocol;
use serde::{Deserialize, Serialize};
include!("kind.rs");

pub mod ids {
    pub type CallId = String;
}
mod domain {
    pub type MessageId = uuid::Uuid;
    pub type SessionId = uuid::Uuid;
    pub type ThreadId = uuid::Uuid;
    pub type TurnId = uuid::Uuid;
    pub type ModelRef = serde_json::Value;
    pub type ExchangeId = uuid::Uuid;
    pub type ImageRef = serde_json::Value; // No media bytes in these display records.
    pub use crate::ids;
    pub use crate::ids::CallId;
    pub use crate::HostedToolKind;
    pub struct HistoryCompactionReport {
        pub changed: bool,
        pub reason: Option<String>,
    }
    #[allow(unused_imports)]
    mod tool {
        include!("tool.rs");
    }
    mod result {
        include!("tool-result.rs");
    }
    pub use result::ToolResult;
    pub use tool::{ToolCall, ToolCallResolution};
    pub mod hosted_tool {
        include!("hosted-tool.rs");
    }
    pub use hosted_tool::{HostedToolConfig, HostedToolActivity, HostedToolStatus,
        WebSearchAction};
    #[derive(PartialEq)]
    pub enum ModelUsageStatus { Completed, Failed }
    pub struct Usage{ pub output_tokens:u32 }
    pub struct ModelRequestUsage {
        pub exchange_id: ExchangeId,
        pub turn_id: Option<TurnId>,
        pub origin: crate::contracts::ModelCallOrigin,
        pub status: ModelUsageStatus,
        pub model: ModelRef,
        pub started_at_ms: i64,
        pub finished_at_ms: Option<i64>,
        pub usage:Option<Usage>,
    }
}
mod model_standard {
    pub type MessagePhase = serde_json::Value;
}
mod contracts {
    pub type ToolTerminalRef = serde_json::Value;
    #[derive(PartialEq)]
    pub enum ModelCallOrigin { Direct, Child }
}
mod core {
    use super::domain::{CallId, ExchangeId, ToolCall, ToolCallResolution, ThreadId, TurnId};
    use serde::{Deserialize, Serialize};
    include!("phase.rs");
    // Only this journal kind is fed to the renderer in the ownership A/B.
    // Other variants are placeholders for the unchanged, exact metrics code.
    pub enum JournalEntry {
        ToolCallRecorded(ToolCallRecorded),
        TurnOpened(()),
        HistoryMutated(()),
        ModelResponseRecorded(ModelResponse),
        TurnSettled(()),
    }
    pub struct ModelResponse {
        pub exchange_id: ExchangeId,
    }
    pub struct JournalRecord {
        pub thread_id: Option<ThreadId>,
        pub turn_id: Option<TurnId>,
        pub entry: JournalEntry,
    }
}
mod protocol {
    include!("dto.rs");
}
pub use protocol::{AppTranscriptMessage, AppTurnMetrics};

mod measuring {
    use std::alloc::{GlobalAlloc, Layout, System};
    use std::cell::Cell;

    #[derive(Clone, Copy, Default)]
    pub struct Stats {
        pub calls: usize,
        pub bytes: usize,
        pub current: i64,
        pub peak: i64,
    }
    thread_local! {
        static CURRENT: Cell<Option<Stats>> = const { Cell::new(None) };
    }
    fn record(old:usize,new:usize,request:bool) {
        let _=CURRENT.try_with(|counter| {
            if let Some(mut s)=counter.get() {
                s.calls+=usize::from(request);
                s.bytes+=if request {new} else {0};
                s.current+=new as i64-old as i64;
                s.peak=s.peak.max(s.current);
                counter.set(Some(s));
            }
        });
    }
    struct Native;
    #[global_allocator]
    static NATIVE:Native=Native;
    unsafe impl GlobalAlloc for Native {
        unsafe fn alloc(&self,layout:Layout)->*mut u8 {
            record(0,layout.size(),true);
            unsafe { System.alloc(layout) }
        }
        unsafe fn alloc_zeroed(&self,layout:Layout)->*mut u8 {
            record(0,layout.size(),true);
            unsafe { System.alloc_zeroed(layout) }
        }
        unsafe fn dealloc(&self,ptr:*mut u8,layout:Layout) {
            record(layout.size(),0,false);
            unsafe { System.dealloc(ptr,layout) }
        }
        unsafe fn realloc(&self,ptr:*mut u8,layout:Layout,new_size:usize)->*mut u8 {
            record(layout.size(),new_size,true);
            unsafe { System.realloc(ptr,layout,new_size) }
        }
    }
    pub fn around<T>(callback:impl FnOnce()->T)->(T,Stats) {
        CURRENT.with(|counter| {
            assert!(counter.replace(Some(Stats::default())).is_none());
            let answer=callback();
            (answer,counter.take().unwrap())
        })
    }
}
mod transcript {
    use crate::{
        domain::{HostedToolActivity, HostedToolStatus, WebSearchAction,ToolCall,ToolResult},
        protocol::{AppTranscriptMessage, AppTranscriptTool},
    };
    use serde_json::Value;
    mod rows {
        include!("rows.rs");
    }
    use rows::TranscriptRows;
    include!("render.rs");

    pub mod journal {
        use super::*;
        use crate::core::{JournalEntry,JournalRecord,OperationOwner,ToolCallRecordPhase,ToolCallRecorded};
        use crate::domain::{CallId,ThreadId,TurnId,ToolCallResolution};
        use crate::measuring::{self,Stats};
        use serde_json::json;
        use std::{collections::{HashMap,HashSet},io::{self,Write}};

        #[path = "metrics.rs"]
        mod metrics;
        // No history mutations pass through this slice; the tested arm is tool-only.
        fn resets_transcript(_: &()) -> bool { false }

        #[derive(Default)]
        struct Timestamps { calls:HashMap<CallId,i64> }
        impl Timestamps {
            fn call(&self,id:&str)->Option<i64> { self.calls.get(id).copied() }
        }
        #[derive(Default)]
        struct TranscriptProjectionState {
            timestamps:Timestamps,
            transcript:TranscriptRows,
            seen_calls:HashSet<CallId>,
        }
        #[cfg(test)]
        enum MessageRole { Assistant, User }
        #[cfg(test)]
        enum ContentPart { HostedToolActivity{activity:HostedToolActivity} }
        #[cfg(test)]
        struct CanonicalMessage {
            hosted:Vec<ContentPart>,
            text:Option<String>,
        }
        #[cfg(test)]
        impl CanonicalMessage {
            fn new(_:MessageRole, hosted:Vec<ContentPart>)->Self {Self{hosted,text:None}}
            fn text(_:MessageRole,text:&str)->Self {Self{hosted:vec![],text:Some(text.to_owned())}}
        }
        impl TranscriptProjectionState {
            /*APPLY_METHODS*/

            fn reset(&mut self) {
                self.transcript.clear();
                self.seen_calls.clear();
            }

            #[cfg(test)]
            fn append_message(&mut self, msg:&CanonicalMessage, _:bool) {
                for ContentPart::HostedToolActivity{activity} in &msg.hosted {
                    append_hosted_tool_activity(&mut self.transcript,activity,None);
                }
                if let Some(text)=&msg.text {
                    self.transcript.push(message_row("user",text.clone(),None));
                }
            }
            #[cfg(test)]
            fn append_tool_result(&mut self,result:&ToolResult) {
                append_transcript_tool_result(&mut self.transcript,result,None);
            }
        }

        #[derive(Default)]
        struct TranscriptVisibility {
            root_threads:HashMap<TurnId,ThreadId>,
            display_tool_calls:HashMap<TurnId,HashSet<CallId>>,
        }
        impl TranscriptVisibility {
            /*VISIBILITY_METHODS*/
        }

        struct TranscriptReplay<'a> {
            visibility:TranscriptVisibility,
            state:TranscriptProjectionState,
            metrics:metrics::TurnUsage<'a>,
        }
        impl TranscriptReplay<'_> {
            /*FINAL-RECORD_METHODS*/
            fn render_record(&mut self, record:&JournalRecord, live_turn_id:Option<TurnId>) {
                let Self{state,visibility,..}=self;
                match &record.entry {
                    /*BORROWED_ARM*/
                    _=>{}
                }
            }
            fn render_payload(&mut self, record:&mut JournalRecord, live_turn_id:Option<TurnId>) {
                let (thread,turn)=(record.thread_id,record.turn_id);
                let state=&mut self.state;
                let visibility=&self.visibility;
                match &mut record.entry {
                    /*OWNED_ARM*/
                    _=>{}
                }
            }
        }
        #[cfg(test)]
        include!("known-test.rs");

        fn fixture_args(shape:usize,n:usize)->Value {
            let text="こ\n🧩 пример q=1&x=\"".repeat(n);
            match shape {
                0=>json!(null),
                1=>json!(i64::MIN),
                2=>json!(text),
                3=>json!([text,{"body":text,"options":[0, 2.1, true, null]},text]),
                4=>json!({"z":text,"а":null,"a":false,"_":[[text]]}),
                5=>Value::Object((0..34).map(|k|(format!("{:02}",33-k),json!([text,k]))).collect()),
                6=>json!({"nested":{"key":text,"attempt":1},"opts":{"z":text,"a":text}}),
                _=>json!([false, null, -1, [["", text]], []]),
            }
        }

        fn phase(perm:usize)->ToolCallRecordPhase {
            let reason=format!("не принято #{perm} 🧯");
            use ToolCallResolution as R;
            let resolution=match perm {
                0=>R::Allowed,1=>R::Approved,
                2=>R::ApprovalDenied{reason},
                3=>R::PolicyDenied{reason},
                4=>R::ValidationFailed{reason},
                5=>R::Unsupported{reason},
                6=>R::HookBlocked{reason},
                7=>return ToolCallRecordPhase::ApprovalRequested{reason},
                _=>unreachable!(),
            };
            ToolCallRecordPhase::Resolved{resolution}
        }

        fn fixture(doc:&[u8], requested:&[u8],scope:usize, apply_owned:bool, reserve_spare:bool)
            ->(Vec<AppTranscriptMessage>, Stats, bool, bool) {
            let root=ThreadId::from_u128(1);
            let turn=TurnId::from_u128(2);
            let mut state=TranscriptProjectionState::default();
            state.timestamps.calls.insert("probe".into(),55);
            let visibility=TranscriptVisibility{
                root_threads:HashMap::from([(turn,root)]),
                display_tool_calls:if scope==4 { HashMap::new() } else {HashMap::from([(turn,HashSet::from(["probe".into()]))])},
            };
            let mut replay=TranscriptReplay{visibility,state,metrics:Default::default()};
            let req:ToolCallRecorded=serde_json::from_slice(requested).unwrap();
            let mut request=JournalRecord{
                thread_id:Some(root),turn_id:Some(turn),entry:JournalEntry::ToolCallRecorded(req),
            };
            if scope!=5 && scope!=4 {
                replay.render_final_record(&mut request,None);
                // Duplicated initial request still does not replace either row.
                replay.render_final_record(&mut request,None);
            }
            if scope==6 {
                replay.state.transcript.push(message_row("user","current".into(),Some(56)));
                append_hosted_tool_activity(&mut replay.state.transcript,&HostedToolActivity::WebSearch{
                    id:"probe".into(),status:HostedToolStatus::Completed,
                    action:WebSearchAction::Search{queries:vec![],sources:vec![]},
                },Some(57));
            }
            if scope==7 { replay.state.reset(); }
            // Read the exact serde contracts used by an owned journal record.
            let mut resolved:ToolCallRecorded=serde_json::from_slice(doc).unwrap();
            if reserve_spare {
                match &mut resolved.call.args {
                    Value::String(s)=>s.reserve(16_384),
                    Value::Array(a)=>a.reserve(256),
                    _=>{},
                }
            }
            let donor=resolved.call.args.as_str().map(|s|s.as_ptr());
            let live_turn_id=(scope==2).then_some(turn);
            let (rows,stat)=measuring::around(|| {
                let mut record=JournalRecord{
                    thread_id:if scope==3 {None} else if scope==1 {Some(ThreadId::from_u128(12))} else {Some(root)},
                    turn_id:Some(turn),entry:JournalEntry::ToolCallRecorded(resolved),
                };
                if apply_owned { replay.render_final_record(&mut record,live_turn_id); }
                else { replay.render_record(&record,live_turn_id); }
                let JournalEntry::ToolCallRecorded(after)=record.entry else {unreachable!()};
                assert_eq!(after.call.raw_arguments.as_deref(),Some("opaque raw arguments"));
                let moved=after.call.args.is_null();
                drop(after);
                let rows=replay.state.transcript.into_finalized_rows(|_| {});
                (rows,moved)
            });
            let (rows,moved)=rows;
            let pointer_reused=donor.is_some_and(|donor| rows.last().and_then(|r|r.tool.as_ref())
                .and_then(|t|t.effective_args.as_ref()?.as_str()).is_some_and(|s|s.as_ptr()==donor));
            (rows,stat,moved,pointer_reused)
        }

        pub fn run() {
            let mut out=io::BufWriter::new(io::stdout().lock());
            let requested=serde_json::to_vec(&ToolCallRecorded{
                call:ToolCall::new("probe","renderer-only",json!({"original":"initial", "alias":[null,false]})),
                phase:ToolCallRecordPhase::Requested{owner:OperationOwner::Tool{call_id:"parent".into()}},
            }).unwrap();
            let(mut admitted,mut all,mut refusals,mut moved_n,mut reused)=(0,0,0,0,0);
            let(mut calls,mut bytes,mut retained,mut max_extra)=(0,0,0,0);
            let(mut direct_calls,mut direct_bytes)=(0,0);
            for scope in 0..8 {
                for perm in 0..8 {
                    for shape in 0..8 {
                        for n in [0,1,4,29] {
                            for spare in [false,true] {
                                let effective=fixture_args(shape,n);
                                let recorded=ToolCallRecorded{
                                    call:ToolCall::new("probe","renderer-only",effective.clone())
                                        .with_raw_arguments("opaque raw arguments"),
                                    phase:phase(perm),
                                };
                                let doc=serde_json::to_vec(&recorded).unwrap();
                                let (b,bs,_,_)=fixture(&doc,&requested,scope,false,spare);
                                let (a,cs,moved,pointer)=fixture(&doc,&requested,scope,true,spare);
                                let aw=serde_json::to_vec(&a).unwrap();
                                let bw=serde_json::to_vec(&b).unwrap();
                                assert!(aw==bw,"owned and borrowed wire parity");
                                all+=1;
                                let scoped=matches!(scope,0|6);
                                let target=matches!(scope,0|1|2|3|6);
                                let last_card=a.last().and_then(|r|r.tool.as_ref());
                                if target {
                                    let card=last_card.unwrap();
                                    if scope!=6 {
                                        assert_eq!((card.parent_call_id.as_deref(),a[0].timestamp_ms),(Some("parent"),Some(55)));
                                        assert_eq!(card.args,json!({"original":"initial","alias":[null,false]}));
                                    } else {
                                        assert_eq!(a[0].tool.as_ref().unwrap().effective_args,None);
                                        assert_eq!(a[1].text,"current");
                                        assert_eq!(a[2].timestamp_ms,Some(57));
                                    }
                                    if scoped && perm<2 {
                                        assert_eq!(card.effective_args.as_ref(),Some(&effective),"accepted effective arguments");
                                        admitted+=1;
                                        moved_n+=usize::from(moved && !effective.is_null());
                                        reused+=usize::from(pointer && !effective.as_str().unwrap_or_default().is_empty());
                                        calls+=cs.calls;
                                        bytes+=cs.bytes;
                                        direct_calls+=bs.calls;
                                        direct_bytes+=bs.bytes;
                                        retained+=cs.current-bs.current;
                                        max_extra=max_extra.max(cs.current-bs.current);
                                    } else if scoped && perm<7 {
                                        assert_eq!(card.status,"failed");
                                        assert_eq!(card.effective_args,None);
                                        refusals+=1;
                                    } else { assert_eq!(card.effective_args,None); }
                                } else {
                                    assert!(last_card.is_none());
                                }
                                if !(scoped && perm<2) && !effective.is_null() {
                                    assert!(!moved,"unrendered record payload should not be taken");
                                }
                                out.write_all(&aw).unwrap();
                                out.write_all(b"\n").unwrap();
                            }
                        }
                    }
                }
            }
            out.flush().unwrap();
            eprintln!("wire={all} accepted={admitted} displayed_denials={refusals} moved_non_null={moved_n} reused_text_buffer={reused}; phase_requests={calls} phase_bytes={bytes} borrowed={direct_calls}/{direct_bytes} retained_difference_sum={retained} retained_max_extra={max_extra}");
        }
    }
}
fn main() {
    transcript::journal::run();
}
