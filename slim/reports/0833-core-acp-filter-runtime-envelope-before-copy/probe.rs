#![allow(dead_code)]
use agent_client_protocol::{Error, Result, schema::v1::*};
use serde_json::{Value, json};
use std::{
    cell::{Cell, RefCell},
    io::{self,Write},
    marker::PhantomData,
    sync::Arc,
};

mod domain {
    use super::*;
    pub type SessionId = uuid::Uuid;
    pub type ThreadId = uuid::Uuid;
    pub type MessageId = uuid::Uuid;
    #[derive(Debug, Clone, serde::Serialize)]
    pub struct ToolCall {
        pub id: String,
        pub name: String,
        pub args: Value,
    }
    #[derive(Debug, Clone, serde::Serialize)]
    pub struct ToolResult {
        pub call_id: String,
        pub ok: bool,
        pub output: String,
        pub error: Option<String>,
        pub metadata: Value,
    }
    // Only the fields the actual projection examines. Full product envelopes
    // contain additional metadata; the real project/overlap/ACP code is linked.
    #[derive(Debug, Clone)]
    pub enum Event {
        TurnStarted { note: String },
        AssistantTextDelta { message_id: MessageId, offset: usize, text: String },
        AssistantMessageCompleted { message_id: MessageId, text: String },
        AssistantReasoningTextDelta { message_id: MessageId, offset: usize, text: String },
        AssistantReasoningMessageCompleted { message_id: MessageId, text: String },
        AssistantReasoningDelta { text:String },
        ToolCallRequested { call: ToolCall },
        ApprovalResolved { call_id: String, approved: bool },
        ToolFinished { result: ToolResult },
        Unprojected { text: String },
    }
    impl Event {
        fn payload_bytes(&self) -> usize {
            match self {
                Self::TurnStarted { note }=>note.len(),
                Self::AssistantTextDelta { text,.. } | Self::AssistantMessageCompleted { text,.. } |
                Self::AssistantReasoningTextDelta { text,.. } | Self::AssistantReasoningMessageCompleted { text,.. } |
                Self::AssistantReasoningDelta { text } | Self::Unprojected { text } => text.len(),
                Self::ToolCallRequested { call }=>call.name.len()+call.id.len(),
                Self::ApprovalResolved { call_id,.. }=>call_id.len(),
                Self::ToolFinished { result }=>result.output.len()+result.error.as_ref().map_or(0,String::len),
            }
        }
    }
    #[derive(Debug)]
    pub struct EventEnvelope {
        pub session_id: SessionId,
        pub thread_id: ThreadId,
        pub event: Event,
    }
    thread_local! {
        pub static CLONES: Cell<(usize,usize)> = const { Cell::new((0,0)) };
    }
    impl Clone for EventEnvelope {
        fn clone(&self)->Self {
            CLONES.with(|counts| {
                let (n,bytes)=counts.get();
                counts.set((n+1,bytes+self.event.payload_bytes()));
            });
            Self { session_id:self.session_id,thread_id:self.thread_id,event:self.event.clone() }
        }
    }
}

mod app_server {
    use super::*;
    use domain::EventEnvelope;
    #[derive(Debug,Clone)]
    pub enum AppServerEvent {
        Runtime { envelope: Box<EventEnvelope> },
        SyntheticNonRuntime,
    }
    mod text_delta {
        include!("overlap.rs");
    }
    mod acp {
        use super::*;
        use crate::domain::{CLONES,Event,MessageId,ToolCall as CoreCall,ToolResult};
        use Event::*;
        mod tool_updates {
            include!("tool-plan.rs");
        }
        mod projection {
            include!("projection.rs");
        }
        use projection::Projection;
        fn internal(error: impl std::fmt::Display) -> Error {
            Error::internal_error().data(serde_json::json!(error.to_string()))
        }

        struct Client;
        struct ConnectionTo<T> {
            notifications: RefCell<Vec<Value>>,
            refusal: Cell<Option<usize>>,
            _kind: PhantomData<T>,
        }
        impl<T> ConnectionTo<T> {
            fn new() -> Self {
                Self{notifications:RefCell::new(Vec::new()),refusal:Cell::new(None),_kind:PhantomData}
            }
            fn send_notification(&self, notification:SessionNotification)->Result<()> {
                let mut pending=self.notifications.borrow_mut();
                if self.refusal.get()==Some(pending.len()){
                    return Err(internal("fixture consumer stopped"));
                }
                let encoded=serde_json::to_value(notification).expect("schema serialization");
                pending.push(encoded["update"].clone());
                Ok(())
            }
        }
        struct Prompt {
            projection: Projection,
            session: SessionId,
        }
        include!("prompt-arm.rs");

        fn id(n:u128)->uuid::Uuid {uuid::Uuid::from_u128(n)}
        fn fetch(scope: u128, thread: u128, event: Event)->Arc<AppServerEvent> {
            Arc::new(AppServerEvent::Runtime{envelope:Box::new(EventEnvelope {
                session_id:id(scope),thread_id:id(thread),event,
            })})
        }
        fn session_string() -> SessionId { SessionId::new("fixture-acp-session") }
        fn text(m:MessageId,offset:usize,text:&str)->Event {
            AssistantTextDelta{message_id:m,offset,text:text.into()}
        }
        fn final_text(m:MessageId,text:&str)->Event {
            AssistantMessageCompleted{message_id:m,text:text.into()}
        }
        fn call(call_id:&str)->Event {
            ToolCallRequested{call:CoreCall{id:call_id.into(),name:"fixture".into(),args:json!({"term":"🪲"})}}
        }
        fn finished(ok:bool, plan_valid:bool, chosen:&str)->Event {
            let mut output=String::with_capacity(4096);
            output.push_str("visible output");
            ToolFinished{result:ToolResult{
                call_id:chosen.into(),ok,output,error:(!ok).then(||"fixture error".to_owned()),
                metadata:json!({"plan":[{"step":"collect","status":if plan_valid{"completed"}else{"unknown"}}]}),
            }}
        }
        fn write_frame(writer:&mut impl Write,data:&Value){
            let bytes=serde_json::to_vec(data).unwrap();
            writer.write_all(&(bytes.len() as u64).to_le_bytes()).unwrap();
            writer.write_all(&bytes).unwrap();
        }

        #[derive(Clone,Copy)]
        enum Scope { Foreign, Before, Starts, Child, Active, NonRuntime }
        struct Step {
            scope: Scope,
            event: Event,
            finish_count:usize,
            error:Option<&'static str>,
            update_kinds:&'static [&'static str],
        }
        impl Step {
            fn new(scope:Scope,event:Event,kinds:&'static[&'static str])->Self {
                Self{scope,event,finish_count:kinds.len(),error:None,update_kinds:kinds}
            }
        }

        pub(super) fn run() {
            let out=io::stdout();
            let mut writer=out.lock();
            let mut envelopes=0;
            let mut accepted=0;
            let mut expected_errors=0;
            let mut rejected_clones=0;
            let mut accepted_clones=0;
            let mut copied_text_bytes=0;
            for flags in 0..128usize {
                let big=flags&1!=0;
                let keep_shared=flags&2!=0;
                let change_root=flags&4!=0;
                let with_error=flags&8!=0;
                let tool_ok=flags&16!=0;
                let plan=flags&32!=0;
                let fail_emit=flags&64!=0;

                let scope=1+flags as u128;
                let mut primary=7;
                if change_root { primary=11; }
                let other=primary+1;
                let m=id(101);
                let next=id(102);
                let large=if big {"介🦀".repeat(1024)}else{"x".into()};
                let mut steps=vec![
                    Step::new(Scope::NonRuntime,Unprojected{text:"non-runtime".into()},&[]),
                    Step::new(Scope::Foreign,TurnStarted{note:large.clone()},&[]),
                    Step::new(Scope::Before,text(m,0,&large),&[]),
                    Step::new(Scope::Starts,TurnStarted{note:large.clone()},&[]),
                    Step::new(Scope::Child,TurnStarted{note:large.clone()},&[]),
                    Step::new(Scope::Child,text(m,0,&large),&[]),
                    Step::new(Scope::Foreign,text(m,0,&large),&[]),
                    Step::new(Scope::Active,AssistantReasoningTextDelta { message_id:m,offset:0,text:"мысль".into() },&["agent_thought_chunk"]),
                    Step::new(Scope::Active,AssistantReasoningMessageCompleted { message_id:m,text:"мысль🦀".into() },&["agent_thought_chunk"]),
                    Step::new(Scope::Active,text(m,0,"é"),&["agent_message_chunk"]),
                    Step::new(Scope::Active,text(m,0,"é界"),&["agent_message_chunk"]),
                    Step::new(Scope::Active,text(m,2,"界"),&[]),
                ];
                if with_error {
                    steps.extend([
                        Step{scope:Scope::Active,event:text(m,1,"bad"),finish_count:0,
                            error:Some("assistant stream has a gap"),update_kinds:&[]},
                        Step{scope:Scope::Active,event:final_text(m,"stale"),finish_count:0,
                            error:Some("completed assistant message changed published text"),update_kinds:&[]},
                    ]);
                }
                steps.extend([
                    Step::new(Scope::Active,final_text(m,"é界🙂"),&["agent_message_chunk"]),
                    Step::new(Scope::Active,final_text(next,"next"),&["agent_message_chunk"]),
                    Step::new(Scope::Active,AssistantReasoningDelta{text:"legacy thought".into()},&["agent_thought_chunk"]),
                    Step::new(Scope::Active,call("one"),&["tool_call"]),
                    Step::new(Scope::Active,ApprovalResolved{call_id:"one".into(),approved:tool_ok},&["tool_call_update"]),
                ]);
                steps.push(match (tool_ok && plan,fail_emit) {
                    (_,true)=>Step{scope:Scope::Active,event:finished(tool_ok,plan,"one"),finish_count:0,
                         error:Some("fixture consumer stopped"),update_kinds:&[]},
                    (true,false)=>Step::new(Scope::Active,finished(tool_ok,plan,"one"),&["tool_call_update","plan"]),
                    (false,false)=>Step::new(Scope::Active,finished(tool_ok,plan,"one"),&["tool_call_update"]),
                });
                steps.extend([
                    Step::new(Scope::Active,Unprojected{text:large.clone()},&[]),
                    Step::new(Scope::Child,call("must not be rendered"),&[]),
                    Step::new(Scope::Active,call("pending"),&["tool_call"]),
                ]);
                let mut prompt=Prompt{projection:Projection::new(id(scope)),session:session_string()};
                let cx=ConnectionTo::new();
                let mut frames=vec![];
                for (n,step) in steps.into_iter().enumerate() {
                    let is_actor=matches!(step.scope,Scope::Active);
                    let runtime=!matches!(step.scope,Scope::NonRuntime);
                    let event=match step.scope {
                        Scope::NonRuntime=>Arc::new(AppServerEvent::SyntheticNonRuntime),
                        Scope::Foreign=>fetch(scope+1000,primary,step.event),
                        Scope::Child=>fetch(scope,other,step.event),
                        Scope::Before|Scope::Starts|Scope::Active=>fetch(scope,primary,step.event),
                    };
                    // Model retained broadcasts without forcing copies in the
                    // unique path. Measure only the projection's data clones.
                    let hold=keep_shared.then(||Arc::clone(&event));
                    CLONES.with(|counter|counter.set((0,0)));
                    cx.refusal.set((step.error==Some("fixture consumer stopped")).then_some(0));
                    let observed=prompt.accept(event,&cx);
                    let (copies,bytes)=CLONES.with(Cell::get);
                    let expected_copies=usize::from(keep_shared && runtime && (is_actor || !cfg!(adapted)));
                    if !cfg!(ignore_copy_check) {
                        assert_eq!(copies,expected_copies,"payload copy flags={flags} step={n}");
                    }
                    drop(hold);
                    let updates=cx.notifications.replace(Vec::new());
                    assert_eq!(updates.len(),step.finish_count,"scope/update count flags={flags} step={n}");
                    for (update,kind) in updates.iter().zip(step.update_kinds) {
                        assert_eq!(update["sessionUpdate"],*kind,"ACP update flags={flags} step={n}");
                    }
                    let error=observed.err().map(|e|serde_json::to_value(e).unwrap());
                    match step.error {
                        Some(message)=>{
                            assert_eq!(error.as_ref().unwrap()["data"],message,"projection/error flags={flags} step={n}");
                            expected_errors+=1;
                        }
                        None=>assert!(error.is_none(),"unexpected error flags={flags} step={n}: {error:?}"),
                    }
                    envelopes+=usize::from(runtime);
                    accepted+=usize::from(is_actor);
                    if is_actor { accepted_clones+=copies; } else { rejected_clones+=copies; }
                    copied_text_bytes+=bytes;
                    frames.push(json!([updates,error]));
                }
                assert!(prompt.projection.fallback_output("must not echo answer twice".into()).is_none());
                let unsettled=prompt.projection.settle_tools().collect::<Vec<_>>();
                assert_eq!(unsettled.len(),1);
                let settled=serde_json::to_value(unsettled).unwrap();
                assert_eq!(settled[0]["toolCallId"],"pending");
                assert_eq!(settled[0]["status"],"failed");
                write_frame(&mut writer,&json!([flags,frames,settled]));
            }
            eprintln!("runtime_envelopes={envelopes} accepted_nonstart={accepted} projection_errors={expected_errors} payload_clones_admitted={accepted_clones} payload_clones_ignored={rejected_clones} synthetic_text_clone_bytes={copied_text_bytes}");
        }

        #[test]
        fn selected_root_is_latched_and_no_answer_fallback_double_sends() {
            let scope=id(42);
            let root=id(11);
            let other=id(15);
            let mut p=Projection::new(scope);
            let mk=|thread_id,event|EventEnvelope{session_id:scope,thread_id,event};
            let begin=|thread|mk(thread,TurnStarted{note:"start".into()});
            assert!(p.collect_event(begin(root)).unwrap().is_empty());
            assert!(p.collect_event(begin(other)).unwrap().is_empty());
            assert!(p.collect_event(mk(other,text(id(7),0,"hidden"))).unwrap().is_empty());
            assert!(p.fallback_output("fallback".into()).is_some());
            assert_eq!(p.collect_event(mk(root,text(id(7),0,"shown"))).unwrap().len(),1);
            assert!(p.fallback_output("fallback".into()).is_none());
        }
    }

    pub(super) fn probe() {acp::run()}
}
fn main() { app_server::probe() }
