#![allow(dead_code)]
mod context_usage;
mod json_size;
mod transcript {
    use std::sync::Arc;
    use proteus_contracts::app_protocol::{AppTranscriptTool,AppTranscriptSubagent};
    pub enum Role { User, Assistant, Reasoning, System }
    pub struct Entry { pub role: Role,pub tool:Option<Arc<AppTranscriptTool>>,pub subagent:Option<Arc<AppTranscriptSubagent>> }
}
mod session;
mod protocol;
use protocol::Outgoing;
mod io;
use std::{hint::black_box,path::Path,sync::Arc};
use proteus_contracts::app_protocol::{AppExecutionState,config::{ConfigSummary,ModelOption,ConfigModel}};
fn fixture(n:usize)->session::Update{
    let config=ConfigSummary {
        cwd:"/fixture/project".into(), profile:"fixture".into(), module_epoch:1,
        model:Some(ConfigModel{provider:"fixture".into(),name:"fixture-1".into(),label:"Fixture 1".into()}),
        model_options:(0..n).map(|i| ModelOption{provider:"fixture".into(),name:format!("fixture-{i}"),label:format!("Model {i}\nМодель"),description:Some(format!("Fixture model {i}: {}", "description text ".repeat(4))),hidden:false,reasoning_efforts:vec!["low".into(),"medium".into(),"high".into()],default_reasoning_effort:Some("high".into())}).collect(),
        ..Default::default()
    };
    session::Update::State{state:Box::new(session::State {
        connected:true, config:Some(Arc::new(config)),
        context:Some(context_usage::ContextUsage::measured(32000,Some(100000))),
        execution:AppExecutionState::default(),pending:None,activity:None,generation_metrics:None
    })}
}
fn encode(update:&session::Update,context:&str, names:Option<&[String]>)->Vec<u8>{
    let frame=Outgoing::SessionUpdate{context, session_dir:Path::new("/fixture/session"),update:update.wire(names)};
    let bytes=io::encoded_size(&frame).unwrap();
    io::encode(&frame,bytes).unwrap()
}
fn main(){
    let args:Vec<_>=std::env::args().collect(); let mode=&args[1];let n:usize=args[2].parse().unwrap();let receivers:usize=args[3].parse().unwrap();let loops:usize=args[4].parse().unwrap();
    let update=fixture(n);let plan=vec!["update_plan".into()];let context="fixture:command";
    let baseline=encode(&update,context,None);
    assert_eq!(baseline,encode(&update,context,Some(&plan)));
    assert_ne!(baseline,encode(&update,"fixture:second",None));
    if mode=="parity" {
        println!("options={n} receivers={receivers} frame_bytes={} before_unique={} proposed_unique={} physical_pipe_bytes={} before_passes={} proposed_passes={}",baseline.len(),receivers*baseline.len(),baseline.len(),receivers*baseline.len(),2*receivers,2);
        return;
    }
    for _ in 0..loops {
        if mode=="before" {
            let frames:Vec<_>=(0..receivers).map(|i| encode(black_box(&update),context,(i==receivers-1).then_some(&plan))).collect();
            black_box(frames);
        } else {
            let once=Arc::new(encode(black_box(&update),context,None));
            let frames:Vec<_>=(0..receivers).map(|_|Arc::clone(&once)).collect();
            black_box(frames);
        }
    }
}
