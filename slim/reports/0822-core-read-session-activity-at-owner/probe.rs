#![allow(dead_code)]
extern crate self as proteus_contracts;
use bytes::Bytes;
use anyhow::{Result, anyhow};
use serde_json::{Value, json, to_value};
use std::{
    collections::{BTreeMap, HashMap},
    future::{Future, poll_fn},
    io::{self, Write},
    path::{Path, PathBuf},
    pin::Pin,
    sync::{Arc, Mutex as StdMutex, OnceLock},
    task::Poll,
};
use tokio::sync::{Mutex, broadcast};

mod domain {
    pub type SessionId = uuid::Uuid;
    #[cfg(test)]
    pub fn new_session_id() -> SessionId {
        uuid::Uuid::new_v4()
    }
}
use domain::SessionId;
mod app_protocol {
    pub mod config;
    pub mod settings;
    pub mod config_builder {
        include!("module-selection.rs");
    }
    mod session_model {
        include!("session.rs");
    }
    pub use session_model::{AppSessionActivity, AppSessionSummary};
    pub mod http {
        use std::path::PathBuf;
        use serde::Deserialize;
        include!("opened.rs");
    }
}
use app_protocol::{
    AppSessionActivity, AppSessionSummary, config::ConfigSummary, http::SessionOpened,
};

mod app_server {
    use super::*;
    // Only the existing wire variant used by this writer is extracted.
    include!("activity-event.rs");
    mod config_summary {
        include!("catalog-scope.rs");
    }
    use config_summary::CatalogScope;

    #[derive(Clone)]
    struct AppServerHandle {
        runs: Arc<Mutex<Runs>>,
        pending_approvals: Arc<Mutex<HashMap<String, ()>>>,
        pending_user_inputs: Arc<Mutex<HashMap<String, ()>>>,
        trace: Arc<StdMutex<Vec<String>>>,
        cwd: PathBuf,
        directory: Option<PathBuf>,
    }
    #[derive(Default)]
    struct Runs {
        root: Option<RunningRun>,
        operations: BTreeMap<String, ()>,
    }
    struct RunningRun {
        info: Info,
    }
    struct Info {
        run_id: String,
    }
    impl Runs {
        fn executing(&self) -> Option<&RunningRun> {
            self.root.as_ref()
        }
    }
    struct HttpAppState;
    include!("control.rs");
    include!("run-ids.rs");
    include!("forward.rs");
    include!("legacy-config.rs");
    include!("publication.rs");
    mod http_view {
        use super::*;
        include!("lifecycle.rs");

        pub(super) async fn opened(host: &HttpAppState, server: &AppServerHandle) -> Result<Value> {
            #[cfg(adapted)]
            { let _ = host; session_opened(server).await }
            #[cfg(not(adapted))]
            { session_opened(host, server).await }
        }
    }
    use http_view::config_summary_with_activity;
    include!("config-route.rs");
    include!("callers.rs");
    impl AppServerHandle {
        fn session_dir_path(&self) -> Option<PathBuf> {
            self.record("directory");
            self.directory.clone()
        }
        fn cwd_path(&self) -> &Path {
            self.record("workspace");
            &self.cwd
        }
        fn record(&self, msg: &str) {
            self.trace.lock().unwrap().push(msg.into());
        }
        async fn project_config_summary(&self, scope: CatalogScope) -> (ConfigSummary, bool) {
            let scope = match scope {
                CatalogScope::All => "all",
                CatalogScope::Local => "local",
                CatalogScope::Cached => "cached",
                CatalogScope::Active => "active",
            };
            self.record(scope);
            (ConfigSummary{
                profile: "fixture".into(),
                display_text: scope.into(),
                ..Default::default()
            }, false)
        }
        async fn rearm_idle_worker_retirement(&self) {
            self.record("rearm");
        }
    }

    #[derive(Clone, Copy, Debug)]
    enum Route {
        Opened,
        ConfigAll,
        ConfigLocal,
        ConfigActive,
        ConfigNormalQuery,
        Stored,
        Live,
        Context,
        Event,
    }
    impl Route {
        fn all() -> [Self;9] {
            [Self::Opened,Self::ConfigAll,Self::ConfigLocal,Self::ConfigActive,
             Self::ConfigNormalQuery,Self::Stored,Self::Live,Self::Context,Self::Event]
        }
        fn expected_trace(self) -> &'static [&'static str] {
            match self {
                Self::Opened => &["directory","workspace"],
                Self::ConfigAll | Self::ConfigNormalQuery => &["all","rearm"],
                Self::ConfigLocal => &["local"],
                Self::ConfigActive => &["active","rearm"],
                _ => &[],
            }
        }
        fn expected(
            self, server: &AppServerHandle, activity: AppSessionActivity,
            id: usize,
        ) -> Value {
            match self {
                Self::Opened => json!({"session_dir":server.directory,"workspace_path":server.cwd,"activity":activity}),
                Self::ConfigAll | Self::ConfigLocal | Self::ConfigActive | Self::ConfigNormalQuery => {
                    let scope=self.expected_trace()[0];
                    to_value(ConfigSummary{profile:"fixture".into(),display_text:scope.into(),activity:Some(activity),..Default::default()}).unwrap()
                }
                Self::Stored => to_value(
                    AppSessionSummary::new("/saved".into(),SessionId::from_u128(id as u128),
                        "/known".into(),8,Some(70),Some("stored".into())).with_activity(activity)
                ).unwrap(),
                Self::Live | Self::Context => to_value(activity).unwrap(),
                Self::Event => json!({"type":"session_activity_updated","session_dir":"/resolved","activity":activity}),
            }
        }
    }
    async fn invocation(server: &AppServerHandle, route: Route,id: usize) -> anyhow::Result<Value> {
        let host = HttpAppState;
        match route {
            Route::Opened => {
                http_view::opened(&host, server).await
            }
            Route::ConfigAll | Route::ConfigLocal | Route::ConfigActive | Route::ConfigNormalQuery => {
                let query = match route {
                    Route::ConfigActive => Some("path=/x&catalog=active"),
                    Route::ConfigLocal => Some("catalog=active"),
                    Route::ConfigNormalQuery => Some("other=catalog=active"),
                    _ => None,
                };
                Ok(to_value(selected_config(&host,server.clone(),query,matches!(route,Route::ConfigLocal)).await?)?)
            }
            Route::Stored => Ok(to_value(matched_catalogue(&host,server,AppSessionSummary::new(
                "/saved".into(),SessionId::from_u128(id as u128),"/known".into(),8,Some(70),Some("stored".into())
            )).await)?),
            Route::Live => Ok(to_value(unmatched_catalogue(&host,server).await)?),
            Route::Context => Ok(to_value(live_context(&host,server.clone()).await)?),
            Route::Event => {
                let (sender,mut receiver)=broadcast::channel(1);
                publish_activity(&sender,server,"/resolved".into()).await;
                let publication=receiver.try_recv().expect("publication available at settlement");
                let encode=|event: &AppServerEvent| Bytes::from(serde_json::to_vec(event).unwrap());
                let frame=publication.sse_frame(encode);
                assert_eq!(frame,publication.sse_frame(|_| panic!("already encoded")));
                Ok(serde_json::from_slice(&frame)?)
            }
        }
    }
    fn table(n: usize) -> HashMap<String, ()> {
        (0..n).map(|i|(i.to_string(),())).collect()
    }
    fn sample(n: usize) -> (AppServerHandle, Vec<String>, usize, usize) {
        let run = (n % 3 != 0).then(|| if n % 4 ==0 {"root/💻"}else{"run-2"});
        let count=(n /3)%5;
        let approvals=(n/15)%3;
        let inputs=(n/45)%3;
        let operations=(0..count).map(|i|(format!("op-{i}"),())).collect();
        let server=AppServerHandle {
            runs: Arc::new(Mutex::new(Runs {
                root:run.map(|run|RunningRun{info:Info{run_id:run.into()}}),
                operations,
            })),
            pending_approvals: Arc::new(Mutex::new(table(approvals))),
            pending_user_inputs: Arc::new(Mutex::new(table(inputs))),
            trace: Arc::new(StdMutex::new(Vec::new())),
            cwd:"/fixture path/каталог".into(),
            directory:(n%11!=0).then(||"/fixture/χ".into()),
        };
        let ids=run.into_iter().map(str::to_owned).chain((0..count).map(|i|format!("op-{i}"))).collect();
        (server,ids,approvals,inputs)
    }
    async fn poll_pending<F:Future>(mut route: Pin<&mut F>,stage:&str) {
        poll_fn(|cx| {
            assert!(route.as_mut().poll(cx).is_pending(),"sample should await {stage}");
            Poll::Ready(())
        }).await;
    }
    fn expect_activity(ids:Vec<String>, approvals:usize, inputs:usize)->AppSessionActivity {
        // Independent priority, counts and identity oracle.
        use app_protocol::AppSessionActivity as Activity;
        let status=if inputs>0 {"waiting_input"} else if approvals>0 {"waiting_approval"}
            else if !ids.is_empty() {"running"} else {"idle"};
        serde_json::from_value::<Activity>(json!({
            "status": status,
            "running_runs":ids.len(),
            "running_run_ids":ids,
            "pending_approvals":approvals,
            "pending_user_inputs":inputs
        })).unwrap()
    }
    fn write_wire(writer: &mut impl Write, data: &Value) {
        let bytes = serde_json::to_vec(data).unwrap();
        writer.write_all(&(bytes.len() as u64).to_le_bytes()).unwrap();
        writer.write_all(&bytes).unwrap();
    }
    pub(super) async fn run() {
        let stdout=io::stdout();
        let mut output=stdout.lock();
        let mut normal=0;
        let mut paused=0;
        let mut refused=0;
        let mut dropped=0;
        for route in Route::all() {
            for id in 0..192 {
                let (server,ids,approvals,inputs)=sample(id);
                let result=invocation(&server,route,id).await;
                let trace=server.trace.lock().unwrap().clone();
                if matches!(route,Route::Opened) && server.directory.is_none() {
                    let error=result.unwrap_err().to_string();
                    assert_eq!(error,"live session has no session directory");
                    assert_eq!(trace,["directory"]);
                    write_wire(&mut output,&json!([error,trace]));
                    refused+=1;
                    continue;
                }
                assert_eq!(trace,route.expected_trace(),"route effects {route:?}");
                let actual=result.unwrap();
                assert_eq!(actual,route.expected(&server,expect_activity(ids,approvals,inputs),id),"activity {route:?} {id}");
                write_wire(&mut output,&json!([actual,trace]));
                normal+=1;
            }
            for id in 1..17 {
                if matches!(route,Route::Opened) && id%11==0 { continue; }
                let (server,old_ids,old_approvals,old_inputs)=sample(id);
                let mut runs=server.runs.lock().await;
                let mut approvals=server.pending_approvals.lock().await;
                let mut inputs=server.pending_user_inputs.lock().await;
                let mut call=Box::pin(invocation(&server,route,id));
                poll_pending(call.as_mut(),"running IDs").await;
                assert_eq!(server.trace.lock().unwrap().as_slice(),route.expected_trace(),"route effects before activity {route:?}");
                runs.operations.insert("zz-now-visible".into(),());
                let expected_ids=old_ids.into_iter().chain(["zz-now-visible".to_owned()]).collect::<Vec<_>>();
                drop(runs);
                poll_pending(call.as_mut(),"approval count").await;
                // These subsequent updates must not cause a second runs sample.
                server.runs.lock().await.operations.insert("too-late".into(),());
                *approvals=table(old_approvals+1);
                drop(approvals);
                poll_pending(call.as_mut(),"input count").await;
                *server.pending_approvals.lock().await=table(old_approvals+2);
                *inputs=table(old_inputs+1);
                drop(inputs);
                let actual=call.await.unwrap();
                assert_eq!(actual,route.expected(&server,expect_activity(expected_ids,old_approvals+1,old_inputs+1),id),
                    "ordered sample mixed snapshots {route:?}");
                let trace=server.trace.lock().unwrap().clone();
                assert_eq!(trace,route.expected_trace());
                write_wire(&mut output,&json!([actual,trace,"paused"]));
                paused+=1;
            }
        }
        for target in 0..3 {
            let (server,_,_,_)=sample(1);
            let run_hold=(target==0).then(||server.runs.try_lock().unwrap());
            let approval_hold=(target==1).then(||server.pending_approvals.try_lock().unwrap());
            let input_hold=(target==2).then(||server.pending_user_inputs.try_lock().unwrap());
            let (sender,mut receiver)=broadcast::channel(1);
            let mut writing=Box::pin(publish_activity(&sender,&server,"/target".into()));
            poll_pending(writing.as_mut(),"abandoned publication").await;
            assert!(matches!(receiver.try_recv(),Err(broadcast::error::TryRecvError::Empty)));
            drop(writing);
            drop((run_hold,approval_hold,input_hold));
            tokio::task::yield_now().await;
            assert!(matches!(receiver.try_recv(),Err(broadcast::error::TryRecvError::Empty)));
            write_wire(&mut output,&json!({"canceled-before":target}));
            dropped+=1;
        }
        eprintln!("views={normal} missing_directory={refused} paused_routes={paused} canceled_publications={dropped}");
    }
}
fn main() {
    tokio::runtime::Builder::new_current_thread().enable_all().build().unwrap()
        .block_on(app_server::run());
}
