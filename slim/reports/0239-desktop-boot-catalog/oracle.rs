//! Isolated lifecycle gate: actual Desktop tabs & boot, synthetic service edges.
//! No live sockets, account, graphics, worker, user profile or workspace.
#![allow(dead_code, unused_imports)]

#[path = "../crates/tabs/src/lib.rs"]
pub mod tabs;
pub use tabs::*;

mod launch {
    use crate::conversations::AgentKind;
    use std::path::PathBuf;
    /*launch*/
}
mod conversations {
    use serde::{Deserialize, Serialize};
    /*agent*/
    pub type ConversationSummary = String;
}
mod startup_trace {
    pub fn span(_: &str) {}
    pub fn mark(_: &str) {}
}
mod async_channel {
    pub struct Receiver<T>(pub T);
}
mod connection {
    use crate::{api::Api, async_channel::Receiver};
    use std::path::PathBuf;
    pub struct BackendGuard;
    pub type PumpItem = PathBuf;
    pub fn spawn_pump(_: Api, dir: PathBuf) -> Receiver<PumpItem> {
        Receiver(dir)
    }
}
mod api {
    use anyhow::{Result, bail};
    use serde_json::{Value, json};
    use std::{
        cell::RefCell,
        path::{Path, PathBuf},
        rc::Rc,
    };

    pub struct Output {
        pub session_dir: PathBuf,
        pub workspace_path: PathBuf,
    }
    pub struct Bootstrap {
        pub session_dir: Option<PathBuf>,
    }
    #[derive(Clone)]
    pub struct Api {
        pub calls: Rc<RefCell<Vec<(String, Value)>>>,
        pub dirs: Vec<(PathBuf, PathBuf)>,
        pub suggest: bool,
    }
    impl Api {
        fn call(&self, endpoint: &str, payload: Value) {
            self.calls.borrow_mut().push((endpoint.to_owned(), payload));
        }
        pub fn connection_id(&self) -> u64 {
            41
        }
        pub fn mark_session_draft(&self, dir: PathBuf) {
            self.call("draft", json!(dir));
        }
        pub fn resume(&self, dir: &Path) -> Result<Output> {
            self.call("/resume", json!(dir));
            let Some((dir, workspace)) = self.dirs.iter().find(|(path, _)| path == dir) else {
                bail!("session unavailable")
            };
            Ok(Output {
                session_dir: if dir.ends_with("redirect") {
                    "other".into()
                } else {
                    dir.clone()
                },
                workspace_path: workspace.clone(),
            })
        }
        pub fn bootstrap(&self) -> Result<Bootstrap> {
            self.call("/bootstrap", Value::Null);
            Ok(Bootstrap {
                session_dir: self
                    .dirs
                    .first()
                    .filter(|_| self.suggest)
                    .map(|p| p.0.clone()),
            })
        }
        pub fn new_session(
            &self,
            source: Option<&Path>,
            workspace: Option<&Path>,
        ) -> Result<Output> {
            self.call(
                "/new-session",
                json!({"source_session_dir":source,"workspace":workspace}),
            );
            Ok(Output {
                session_dir: "/sessions/fresh-config".into(),
                workspace_path: workspace.unwrap_or(Path::new("/workspace")).into(),
            })
        }
    }
}
mod agents {
    pub mod codex {
        use std::{path::Path, sync::Arc};
        pub type Model = String;
        pub struct CodexService {
            pub expected: Vec<String>,
            pub fail: bool,
        }
        #[derive(Debug)]
        pub struct Remote {
            pub message: String,
        }
        #[derive(Debug)]
        pub enum Error {
            Remote(Remote),
            Disconnected,
        }
        impl std::fmt::Display for Error {
            fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
                write!(f, "{self:?}")
            }
        }
        impl std::error::Error for Error {}
        pub struct Thread {
            pub id: String,
        }
        impl Thread {
            pub fn thread_id(&self) -> &str {
                &self.id
            }
        }
        pub struct History {
            pub data: Vec<u8>,
        }
        pub struct Opened {
            pub metadata: Thread,
            pub handle: Thread,
            pub history: History,
        }
        fn opened(id: &str) -> Opened {
            Opened {
                metadata: Thread { id: id.into() },
                handle: Thread { id: id.into() },
                history: History { data: vec![] },
            }
        }
        impl CodexService {
            pub fn new_thread(&self, _: &Path) -> Result<Opened, Error> {
                assert!(self.expected.is_empty());
                Ok(opened("opaque:own-new"))
            }
            pub fn is_connected(&self) -> bool {
                true
            }
            pub fn resume(&self, id: &str) -> Result<Opened, Error> {
                assert!(self.expected.iter().any(|s| s == id), "{id}");
                if id == "opaque:disconnected" {
                    return Err(Error::Disconnected);
                }
                if self.fail && id.contains("missing") {
                    return Err(Error::Remote(Remote {
                        message: "synthetic missing thread".into(),
                    }));
                }
                Ok(opened(id))
            }
            pub fn models(&self) -> Result<Arc<[Model]>, Error> {
                Ok(Arc::from(["model".to_owned()]))
            }
        }
    }
}

mod workspace {
    use crate::{
        agents::codex::{CodexService, Model, Opened},
        api::Api,
        async_channel, connection,
        tabs::{ChatKey, ChatSpaces, TabLayout},
    };
    use anyhow::Result;
    use std::{
        collections::{BTreeMap, HashMap},
        path::PathBuf,
        sync::Arc,
        time::Instant,
    };

    mod startup {
        use crate::async_channel;
        /*boot*/
        mod tests {
            use super::*;
            use crate::tabs::{Edge, PaneId};
            use serde_json::{Value, json};
            /*testcases*/
            fn codex_peer_many(expected_resume: &[&str], fail: bool) -> CodexService {
                CodexService {
                    expected: expected_resume.iter().copied().map(String::from).collect(),
                    fail,
                }
            }
            /*paths*/
            struct Server(Api);
            impl Server {
                /*server*/
                fn start_in_with_suggestion(dirs: &[(&str, &str)], suggest: bool) -> Self {
                    Self(Api {
                        calls: Default::default(),
                        dirs: dirs.iter().map(|&(d, w)| (d.into(), w.into())).collect(),
                        suggest,
                    })
                }
                fn api(&self) -> Api {
                    self.0.clone()
                }
                fn calls(&self) -> Vec<(String, Value)> {
                    self.0.calls.borrow().clone()
                }
            }
        }
        pub(super) fn simulate(mask: usize, calls: &mut Api) -> Result<Boot> {
            let mut saved = TabLayout::default();
            saved.open("chat:/sessions/hidden", |_| false);
            for (idx, id) in [
                "chat:/sessions/live",
                "chat:/sessions/deleted",
                "chat:/sessions/redirect",
                "codex:opaque:target",
                "codex:opaque:missing",
                "codex:opaque:disconnected",
                "files:note",
                "chat:/sessions/owner",
            ]
            .iter()
            .enumerate()
            {
                if mask % 8 == idx {
                    saved.open(id, |_| false);
                }
            }
            let opts = LaunchOptions {
                workspace: "/chosen-project".into(),
                target: crate::launch::Target::Spawn { profile: None },
                agent: if mask & 8 == 0 {
                    AgentKind::Proteus
                } else {
                    AgentKind::Codex
                },
                startup: if mask & 16 == 0 {
                    StartupIntent::Restore
                } else {
                    StartupIntent::Fresh
                },
            };
            calls.suggest = mask & 32 != 0;
            let owner = if mask & 64 == 0 {
                None
            } else {
                Some("chat:/sessions/owner")
            };
            boot_with_owner(
                &opts,
                &saved,
                owner,
                |_, preferred| {
                    calls
                        .calls
                        .borrow_mut()
                        .push(("preferred".to_owned(), serde_json::json!(preferred)));
                    if mask & 128 != 0 {
                        anyhow::bail!("Core connection refused")
                    }
                    Ok((calls.clone(), None))
                },
                |_| {
                    Ok(CodexService {
                        expected: if mask & 16 == 0 && (3..=5).contains(&(mask % 8)) {
                            vec![
                                ["opaque:target", "opaque:missing", "opaque:disconnected"]
                                    [mask % 8 - 3]
                                    .to_owned(),
                            ]
                        } else {
                            vec![]
                        },
                        fail: true,
                    })
                },
            )
        }
    }
    use startup::Boot;
    #[derive(Debug, PartialEq)]
    enum Status {
        Waiting,
        Ready,
        Failed(String),
    }
    #[derive(Default)]
    struct Windows {
        services: Vec<String>,
    }
    impl Windows {
        fn set_core(&mut self, _: Api, _: Option<connection::BackendGuard>) {
            self.services.push("core".into());
        }
        fn watch_backend(&mut self, id: u64, _: &mut Context<Workspace>) {
            self.services.push(format!("watch {id}"));
        }
        fn set_codex(&mut self, _: CodexService, _: &mut Context<Workspace>) {
            self.services.push("codex".into());
        }
    }
    struct Window;
    struct Context<T>(usize, std::marker::PhantomData<T>);
    impl<T> Context<T> {
        fn notify(&mut self) {
            self.0 += 1;
        }
    }
    struct Workspace {
        sessions: Vec<crate::conversations::ConversationSummary>,
        sessions_arrived: Option<Instant>,
        api: Option<Api>,
        windows: Windows,
        spaces: ChatSpaces,
        startup_streams: HashMap<PathBuf, async_channel::Receiver<connection::PumpItem>>,
        session_projects: HashMap<PathBuf, PathBuf>,
        status: Status,
        log: Vec<String>,
    }
    impl Workspace {
        /*finish*/
        fn restore_chats(
            &mut self,
            restored: Vec<PathBuf>,
            resumed: Vec<PathBuf>,
            _: &mut Window,
            _: &mut Context<Self>,
        ) {
            assert_eq!(self.status, Status::Ready);
            assert!(self.sessions.is_empty() && self.sessions_arrived.is_none());
            assert_eq!(self.sessions.capacity(), 0);
            for (key, value) in &self.startup_streams {
                assert_eq!(key, &value.0);
            }
            self.log.push(format!("restore {restored:?}/{resumed:?}"));
        }
        fn select_chat_space(&mut self, key: &ChatKey, _: &mut Context<Self>) {
            self.spaces.select(&key.tab_id());
            self.log.push(format!("select {key:?}"));
        }
        fn insert_codex_chat(
            &mut self,
            opened: Opened,
            models: Arc<[Model]>,
            is_new: bool,
            _: &mut Window,
            _: &mut Context<Self>,
        ) {
            self.log
                .push(format!("insert {} {models:?} {is_new}", opened.metadata.id));
        }
        fn fail_chat_resume(&mut self, id: &str, err: String, _: &mut Context<Self>) {
            self.log.push(format!("failed {id} {err}"));
        }
        fn report(&mut self, err: String, _: &mut Context<Self>) {
            self.log.push(format!("error {err}"));
        }
        fn tab_layout(&self, _: &mut Context<Self>) -> TabLayout {
            self.spaces.active_layout().clone()
        }
        fn sync_chats(&mut self, _: Option<&TabLayout>, _: &mut Context<Self>) {
            self.log.push("sync".into());
        }
        fn add_chat(&mut self, dir: PathBuf, _: Option<()>, _: &mut Window, _: &mut Context<Self>) {
            self.log.push(format!("open {dir:?}"));
        }
        fn focus_active_chat(&mut self, _: &mut Window, _: &mut Context<Self>) {
            self.log.push("focus".into());
        }
        fn refresh_sessions(&mut self, _: &mut Context<Self>) {
            self.log.push("refresh Core".into());
        }
        fn refresh_codex_sessions(&mut self, _: &mut Context<Self>) {
            self.log.push("refresh Codex".into());
        }
    }
    #[test]
    fn differential() {
        use std::io::Write;
        let mut file = std::fs::File::create("updates.txt").unwrap();
        let mut successes = 0;
        for mask in 0usize..256 {
            for seed in 0usize..6 {
                let mut api = Api {
                    calls: Default::default(),
                    dirs: ["live", "owner", "redirect"]
                        .into_iter()
                        .map(|id| {
                            (
                                format!("/sessions/{id}").into(),
                                format!("/project-{id}").into(),
                            )
                        })
                        .collect(),
                    suggest: false,
                };
                let boot = startup::simulate(mask, &mut api);
                let projects = boot.as_ref().ok().map(|b| b.projects.clone());
                let count = [0, 0, 2][seed / 2];
                let mut sessions = Vec::with_capacity([0, 8, 32][seed / 2]);
                sessions.resize(count, "old".to_string());
                let arrived = if seed % 2 != 0 {
                    Some(Instant::now())
                } else {
                    None
                };
                let cap = sessions.capacity();
                let mut ws = Workspace {
                    sessions,
                    sessions_arrived: arrived,
                    api: None,
                    windows: Windows::default(),
                    startup_streams: HashMap::from([(
                        "old".into(),
                        async_channel::Receiver("old".into()),
                    )]),
                    session_projects: HashMap::from([("old".into(), "old".into())]),
                    status: Status::Waiting,
                    log: vec![],
                    spaces: ChatSpaces::default(),
                };
                let mut cx = Context(0, Default::default());
                ws.finish_startup(boot, &mut Window, &mut cx);
                assert_eq!(cx.0, 1);
                if let Some(expected) = projects {
                    successes += 1;
                    assert_eq!(ws.status, Status::Ready);
                    assert_eq!(ws.session_projects, expected);
                    assert!(ws.sessions.is_empty() && ws.sessions_arrived.is_none());
                    assert_eq!(ws.sessions.capacity(), 0);
                    assert!(ws.log.first().unwrap().starts_with("restore "));
                    assert_eq!(
                        ws.log[ws.log.len() - 2..],
                        ["refresh Core", "refresh Codex"]
                    );
                } else {
                    assert!(matches!(ws.status, Status::Failed(_)));
                    assert_eq!(ws.sessions.len(), count);
                    assert_eq!(ws.sessions.capacity(), cap);
                    assert_eq!(ws.sessions_arrived, arrived);
                    assert!(ws.log.is_empty() && ws.windows.services.is_empty());
                    assert_eq!(
                        ws.session_projects,
                        HashMap::from([("old".into(), "old".into())])
                    );
                }
                let mut streams = ws.startup_streams.keys().collect::<Vec<_>>();
                streams.sort();
                let projects = ws.session_projects.iter().collect::<BTreeMap<_, _>>();
                writeln!(
                    file,
                    "{mask} {seed} {:?} {:?} {:?} {:?} {} {} {} {} {streams:?} {projects:?}",
                    ws.status,
                    ws.windows.services,
                    ws.log,
                    api.calls.borrow(),
                    ws.api.is_some(),
                    ws.sessions.len(),
                    ws.sessions.capacity(),
                    ws.sessions_arrived.is_some()
                )
                .unwrap();
            }
        }
        assert!(successes > 0 && successes < 1536);
        println!(
            "startup samples={} successful={} failed={}",
            1536,
            successes,
            1536 - successes
        );
    }
}
