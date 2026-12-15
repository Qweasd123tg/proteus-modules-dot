#![allow(dead_code, unreachable_patterns)] // The original non-exhaustive DTOs are external to Core.
extern crate self as proteus_model_contracts;
use serde::{Deserialize, Serialize};
include!("kind.rs");

mod domain {
    pub type MessageId = uuid::Uuid;
    pub type SessionId = uuid::Uuid;
    pub type ImageRef = serde_json::Value; // Not populated by providers' tool cards.
    pub type CallId = String;
    pub type ModelRef = serde_json::Value;
    pub struct HistoryCompactionReport {
        pub changed: bool,
        pub reason: Option<String>,
    }
    pub mod hosted_tool {
        include!("hosted-tool.rs");
    }
    pub use hosted_tool::{Citation, FileSearchResult, HostedToolActivity, HostedToolStatus,
        WebSearchAction, WebSearchSource};
}
mod model_standard {
    pub type MessagePhase = serde_json::Value;
}
mod contracts {
    pub type ToolTerminalRef = serde_json::Value;
}
mod protocol {
    include!("dto.rs");
}

mod measuring {
    use std::alloc::{GlobalAlloc, Layout, System};
    use std::cell::Cell;

    thread_local! {
        static CURRENT: Cell<Option<(usize,usize)>> = const { Cell::new(None) };
    }
    fn count(size:usize) {
        let _=CURRENT.try_with(|counter| {
            if let Some((calls,bytes))=counter.get() {
                counter.set(Some((calls+1,bytes+size)));
            }
        });
    }
    struct Native;
    #[global_allocator]
    static NATIVE:Native=Native;
    unsafe impl GlobalAlloc for Native {
        unsafe fn alloc(&self,layout:Layout)->*mut u8 {
            count(layout.size());
            unsafe { System.alloc(layout) }
        }
        unsafe fn alloc_zeroed(&self,layout:Layout)->*mut u8 {
            count(layout.size());
            unsafe { System.alloc_zeroed(layout) }
        }
        unsafe fn dealloc(&self,ptr:*mut u8,layout:Layout) {
            unsafe { System.dealloc(ptr,layout) }
        }
        unsafe fn realloc(&self,ptr:*mut u8,layout:Layout,new_size:usize)->*mut u8 {
            count(new_size);
            unsafe { System.realloc(ptr,layout,new_size) }
        }
    }
    pub fn around(callback:impl FnOnce())->(usize,usize) {
        CURRENT.with(|counter| {
            assert_eq!(counter.replace(Some((0,0))),None);
            callback();
            counter.take().unwrap()
        })
    }
}

mod transcript {
    use crate::{
        domain::{Citation, FileSearchResult, HostedToolActivity, HostedToolStatus, WebSearchAction, WebSearchSource},
        protocol::{AppTranscriptMessage, AppTranscriptTool},
    };
    use serde_json::{Value, json};
    use std::io::{self, Write};

    mod rows {
        include!("rows.rs");
    }
    use rows::TranscriptRows;
    include!("transcript-render.rs");
    #[cfg(test)]
    include!("known-test.rs");

    fn action(n:usize, variant:usize, size:usize) -> WebSearchAction {
        let url=format!("https://example.test/file-{n}?q=한 글&quote=\"&s=🪲");
        let repeated=["","très","🧱","ä\n界", "\u{0000} control"][n%5].repeat(size);
        match variant {
            0 => WebSearchAction::Search {
                queries:(0..n%6).map(|i|format!("{i} {repeated}")).collect(),
                sources:(0..n%4).map(|i|WebSearchSource::new(
                    format!("{url}-{i}"),(i%2==0).then(||repeated.clone()),
                    (i%3==0).then(||"url".to_owned()))).collect(),
            },
            1 => WebSearchAction::OpenPage { url },
            2 => WebSearchAction::FindInPage { url, pattern:repeated },
            _ => WebSearchAction::Unknown {
                name:format!("raw-{n}"),
                raw:match n%5 {
                    0 => json!({"nested":{"z":repeated,"α":[false,null,true]},"id":"opaque"}),
                    1 => json!([1,-2,3.5,[repeated.clone(),repeated]]),
                    2 => json!(null),
                    3 => json!(repeated),
                    _ => json!({"query":"value","activity":{"action":"nested only"}}),
                },
            },
        }
    }

    fn file(n:usize, status:HostedToolStatus, size:usize, id:String) -> HostedToolActivity {
        let mut results=Vec::new();
        for i in 0..n%5 {
            let attrs=match i%4 {
                0=>json!({"one":i,"two":[true,false,null],"nested":{"✓":n}}),
                1=>json!([i,n,1.25]),
                2=>Value::Null,
                _=>json!(format!("末 {i}")),
            };
            let score=match n%6 {
                0=>None,1=>Some(0.5),2=>Some(-0.0),3=>Some(f64::NAN),4=>Some(f64::INFINITY),_=>Some(-1.5),
            };
            results.push(FileSearchResult::new(
                format!("file-{n}-{i}"),
                (n%2==0).then(||format!("文{name}",name="💠".repeat(size))),
                score,
                (i%2==0).then(||format!("結果\n{}", "данные".repeat(size))),
                attrs
            ));
        }
        HostedToolActivity::FileSearch {
            id,status,
            queries:(0..n%7).map(|i|format!("{i}→{}", "s\u{2003}🧪".repeat(size))).collect(),
            results,
        }
    }
    fn active(n:usize)->HostedToolStatus {
        match n {
            0=>HostedToolStatus::Completed,
            1=>HostedToolStatus::InProgress,
            2=>HostedToolStatus::Searching,
            3=>HostedToolStatus::Failed,
            4=>HostedToolStatus::Unknown("done".into()),
            _=>HostedToolStatus::Unknown("🪁 custom".into()),
        }
    }
    fn expected_tool(
        activity:&HostedToolActivity,citations:&[Citation],
        finalized:bool,
    )->Value {
        let current=activity.status();
        let status=match (current,finalized) {
            (HostedToolStatus::Completed,_)=>"done",
            (HostedToolStatus::Failed,_)=>"failed",
            (HostedToolStatus::InProgress|HostedToolStatus::Searching,true)=>"interrupted",
            (HostedToolStatus::InProgress|HostedToolStatus::Searching,false)=>"running",
            _=>"unknown",
        };
        let complete=matches!(current,HostedToolStatus::Completed);
        let (args,result)=match activity {
            HostedToolActivity::WebSearch{action,..}=>(
                serde_json::to_value(action).unwrap(),
                match action {
                    WebSearchAction::OpenPage{url} if complete=>Some(format!("opened {url}")),
                    WebSearchAction::FindInPage{url,pattern} if complete=>Some(format!("searched {url} for {pattern}")),
                    WebSearchAction::Search{queries,sources}=>{
                        let q=if queries.len()==1{"query"}else{"queries"};
                        let s=if sources.len()==1{"source"}else{"sources"};
                        Some(format!("{} search {q}; {} {s}",queries.len(),sources.len()))
                    }
                    WebSearchAction::Unknown{name,..}=>Some(format!("provider action: {name}")),
                    _=>None,
                },
            ),
            HostedToolActivity::FileSearch{queries,results,..}=>{
                let q=if queries.len()==1{"query"}else{"queries"};
                let r=if results.len()==1{"result"}else{"results"};
                (json!({"queries":queries,"result_count":results.len()}),
                 Some(format!("{} {q}; {} {r}",queries.len(),results.len())))
            }
        };
        json!({"call_id":activity.id(),"name":activity.kind().as_str(),"args":args,
               "effective_args":null,"status":status,"result":result,
               "metadata":{"provider_hosted":true,"activity":activity,"citations":citations}})
    }
    fn selected(
        activity: &HostedToolActivity, citations:&[Citation],finalized:bool,timestamp:Option<i64>
    )->Value {
        json!({"message_id":null,"timestamp_ms":timestamp,"phase":null,"role":"system","text":"",
               "images":[],"tool":expected_tool(activity,citations,finalized),"subagent":null,"streaming":false})
    }
    fn write_frame(out:&mut impl Write,rows:&[AppTranscriptMessage]) -> Vec<Value> {
        let bytes=serde_json::to_vec(rows).unwrap();
        out.write_all(&(bytes.len() as u64).to_le_bytes()).unwrap();
        out.write_all(&bytes).unwrap();
        serde_json::from_slice(&bytes).unwrap()
    }
    pub(super) fn run() {
        let out=io::stdout();
        let mut writer=out.lock();
        let mut combinations=0;
        let mut web_count=0;
        let mut file_count=0;
        let mut mixed=0;
        let mut allocator=[(0usize,0usize);2];
        for n in 0..48usize {
            for kind in 0..5usize {
                for state in 0..6usize {
                    let size=[0,1,9,64,200,384][(n+state+kind)%6];
                    let id=format!("fixture {n} {state} 🔍");
                    let activity=if kind==4 {
                        file(n,active(state),size,id.clone())
                    } else {
                        HostedToolActivity::WebSearch{id:id.clone(),status:active(state),action:action(n,kind,size)}
                    };
                    let url=Citation::Url {start_index:n as u32,end_index:100_000,
                        title:"Источник 🧪".into(),url:"https://example.test/citation".into()};
                    let doc=Citation::File{index:5,file_id:"file-opaque".into(),filename:"чертёж.md".into()};
                    let correct=if kind==4 {doc.clone()} else {url.clone()};
                    let wrong=if kind==4 {url.clone()} else {doc.clone()};
                    let timestamp=(n%2==0).then_some(i64::try_from(n).unwrap()+10_000);
                    let mut frame=TranscriptRows::default();
                    // A citation before any tool has no fallback card.
                    append_citation_metadata(&mut frame,&correct);
                    let (calls,bytes)=crate::measuring::around(||
                        append_hosted_tool_activity(&mut frame,&activity,timestamp));
                    let metric=&mut allocator[usize::from(kind==4)];
                    metric.0+=calls;
                    metric.1+=bytes;
                    append_citation_metadata(&mut frame,&wrong);
                    append_citation_metadata(&mut frame,&correct);
                    let live=write_frame(&mut writer,&frame.rows);
                    assert_eq!(live,vec![selected(&activity,std::slice::from_ref(&correct),false,timestamp)],
                        "live raw provider fields {n} {kind} {state}");
                    let settled=frame.into_finalized_rows(|_| {});
                    let finalized=write_frame(&mut writer,&settled);
                    assert_eq!(finalized,vec![selected(&activity,std::slice::from_ref(&correct),true,timestamp)],
                        "settled raw provider fields {n} {kind} {state}");
                    // The history projection uses this same renderer with a more
                    // recent same-kind card and a different-kind card in between.
                    if (n+kind+state)%3==0 {
                        let mut frame=TranscriptRows::default();
                        let mirror=if kind==4{
                            HostedToolActivity::WebSearch{id:id.clone(),status:HostedToolStatus::Completed,
                                action:action(n,0,size/2)}
                        }else{
                            file(n,HostedToolStatus::Completed,size/2,id.clone())
                        };
                        append_hosted_tool_activity(&mut frame,&activity,timestamp);
                        append_citation_metadata(&mut frame,&correct);
                        append_hosted_tool_activity(&mut frame,&mirror,Some(-1));
                        append_citation_metadata(&mut frame,&wrong);
                        append_hosted_tool_activity(&mut frame,&activity,Some(22));
                        append_citation_metadata(&mut frame,&correct);
                        append_citation_metadata(&mut frame,&correct);
                        let lines=frame.into_finalized_rows(|_|{});
                        let actual=write_frame(&mut writer,&lines);
                        let expects=vec![
                            selected(&activity,std::slice::from_ref(&correct),true,timestamp),
                            selected(&mirror,std::slice::from_ref(&wrong),true,Some(-1)),
                            selected(&activity,&[correct.clone(),correct],true,Some(22)),
                        ];
                        assert_eq!(actual,expects,"independent citation targets {n} {kind} {state}");
                        mixed+=1;
                    }
                    combinations+=1;
                    file_count+=usize::from(kind==4);
                    web_count+=usize::from(kind!=4);
                }
            }
        }
        eprintln!("hosted_cases={combinations} web={web_count} file={file_count} duplicate_card_series={mixed} web_requests_bytes={:?} file_requests_bytes={:?}",allocator[0],allocator[1]);
    }
}
fn main(){transcript::run()}
