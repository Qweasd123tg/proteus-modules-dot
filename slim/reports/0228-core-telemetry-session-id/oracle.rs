#![allow(dead_code, unused_imports)]
use proteus_contracts::{domain, model_standard};
mod identity;
mod json_size;
mod paths;
mod reference;
mod summary;
use crate::domain::{
    Event, EventContext, EventEnvelope, HistoryCompactionReport, ModelRef, SessionId,
    TokenUsageSnapshot, ToolResult,
};
use crate::model_standard::{CanonicalMessage, MessageRole};
use anyhow::{Result, anyhow};
use proteus_contracts::app_protocol::*;
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex};
mod core {
    use super::*;
    pub(crate) use crate::{
        identity::canonicalize_unmaterialized_path as canonicalize_session_dir_ref,
        paths::event_log_path, reference::physical_config_path, summary::summarize_context_history,
    };
    include!("canonical.rs");
    #[derive(Clone)]
    pub struct SessionStore {
        pub id: SessionId,
        pub cwd: PathBuf,
        pub fresh: bool,
        pub calls: Arc<Mutex<Vec<&'static str>>>,
    }
    pub type StorageService = SessionStore;
    impl SessionStore {
        pub fn mark(&self, s: &'static str) {
            self.calls.lock().unwrap().push(s);
        }
        pub fn open(store: StorageService, _: PathBuf) -> Result<Self> {
            store.mark("open");
            Ok(store)
        }
        pub fn workspace_path(&self) -> Result<PathBuf> {
            self.mark("workspace");
            Ok(self.cwd.clone())
        }
        pub fn location(store: StorageService, _: PathBuf) -> Result<(SessionId, PathBuf)> {
            store.mark("location");
            Ok((store.id, store.cwd.clone()))
        }
        pub fn fresh_context_summary(&self) -> Option<AppContextHistorySummary> {
            self.mark("fresh");
            self.fresh.then(|| summarize_context_history(&messages()))
        }
        pub fn session_id(&self) -> SessionId {
            self.mark("id");
            self.id
        }
    }
}
use crate::core::{SessionStore, StorageService};
fn messages() -> Vec<CanonicalMessage> {
    vec![
        CanonicalMessage::text(MessageRole::User, "hello 🦀"),
        CanonicalMessage::text(MessageRole::Assistant, "ответ"),
    ]
}
mod app_server {
    use super::*;
    mod path_utils;
    use path_utils::paths_equal;
    mod context_map;
    use context_map::{ContextMapInput, HistorySource};
    mod read_model {
        use super::*;
        pub(super) fn current_context_summary(
            store: &SessionStore,
        ) -> Result<AppContextHistorySummary> {
            store.mark("stored");
            Ok(crate::summary::summarize_context_history(&messages()))
        }
    }
    struct Runtime {
        store: SessionStore,
        dir: Option<PathBuf>,
    }
    impl Runtime {
        fn session_id(&self) -> SessionId {
            self.store.session_id()
        }
        fn session_store(&self) -> Option<&SessionStore> {
            self.dir.as_ref().map(|_| &self.store)
        }
        fn session_dir(&self) -> Option<&Path> {
            self.dir.as_deref()
        }
        async fn history(&self) -> Result<Vec<CanonicalMessage>> {
            self.store.mark("history");
            Ok(messages())
        }
    }
    struct Events(bool);
    impl Events {
        fn history_is_provisional(&self) -> bool {
            self.0
        }
    }
    struct Log {
        path: PathBuf,
    }
    struct Config {
        event_log: Log,
    }
    struct AppServerHandle {
        storage: Option<StorageService>,
        runtime: Runtime,
        events: Events,
        cwd: PathBuf,
        live_event_log_path: PathBuf,
        config: tokio::sync::RwLock<Config>,
        config_path: Option<PathBuf>,
    }
    include!("parents.rs");
    fn stream(path: &Path, kind: u8, dir: &Path) {
        fn envelope(id: u128, n: u64, event: Event) -> EventEnvelope {
            let mut e = EventEnvelope::new(
                EventContext::new(
                    SessionId::from_u128(id),
                    SessionId::from_u128(12),
                    Some(SessionId::from_u128(200 + id)),
                ),
                n,
                event,
            );
            e.timestamp_ms = (100 - n) as i64;
            e
        }
        if kind == 0 {
            return;
        }
        if kind == 1 {
            std::fs::write(path, b"").unwrap();
            return;
        }
        if kind == 6 {
            std::fs::write(path, b"\xff\n").unwrap();
            return;
        }
        if kind == 7 {
            std::fs::create_dir(path).unwrap();
            return;
        }
        let mut data = Vec::new();
        let mut report = HistoryCompactionReport::unchanged(3, Some("compact".into()));
        report.summary = Some("do not include".into());
        report.metadata = serde_json::json!({"text":"do not include"});
        let events = vec![
            envelope(
                1,
                1,
                Event::SessionStarted {
                    session_id: SessionId::from_u128(1),
                    cwd: dir.to_owned(),
                    model: None,
                    session_dir: Some(dir.to_owned()),
                },
            ),
            envelope(
                1,
                2,
                Event::ContextBuilt {
                    chunks: 11,
                    token_estimate: Some(17),
                },
            ),
            envelope(
                2,
                3,
                Event::ContextBuilt {
                    chunks: 22,
                    token_estimate: None,
                },
            ),
            envelope(
                1,
                4,
                Event::TokenUsageUpdated {
                    usage: TokenUsageSnapshot::new(ModelRef::new("p", "one"), 11, vec![]),
                },
            ),
            envelope(
                2,
                5,
                Event::TokenUsageUpdated {
                    usage: TokenUsageSnapshot::new(ModelRef::new("p", "two"), 22, vec![]),
                },
            ),
            envelope(
                1,
                6,
                Event::ToolFinished {
                    result: ToolResult::error("x".into(), "private"),
                },
            ),
            envelope(2, 7, Event::HistoryCompactionCompleted { report }),
            envelope(
                1,
                8,
                Event::TokenUsageUpdated {
                    usage: TokenUsageSnapshot::new(ModelRef::new("p", "last"), 33, vec![]),
                },
            ),
        ];
        for (i, e) in events.iter().enumerate() {
            if kind == 4 && i != 0 {
                continue;
            }
            serde_json::to_writer(&mut data, e).unwrap();
            data.push(b'\n');
        }
        if kind == 3 {
            data.extend_from_slice(b"\nnot-json\n{\"unfinished\"");
        }
        if kind == 5 {
            data.pop();
        }
        std::fs::write(path, data).unwrap();
    }
    #[tokio::test]
    async fn differential() {
        let root = tempfile::tempdir().unwrap();
        let root = root.path().canonicalize().unwrap();
        let dir = root.join("same-directory");
        for kind in 0..8u8 {
            let log = root.join(format!("log-{kind}"));
            stream(&log, kind, &dir);
            for id in [0u128, 1, 2, 3] {
                let sid = SessionId::from_u128(id);
                for lane in 0..6u8 {
                    let stored = lane >= 4;
                    let store = SessionStore {
                        id: sid,
                        cwd: root.clone(),
                        fresh: lane == 2 || lane == 5,
                        calls: Default::default(),
                    };
                    let server = AppServerHandle {
                        storage: Some(store.clone()),
                        runtime: Runtime {
                            store: store.clone(),
                            dir: (lane != 0).then(|| dir.clone()),
                        },
                        events: Events(lane == 3),
                        cwd: root.clone(),
                        live_event_log_path: log.clone(),
                        config: tokio::sync::RwLock::new(Config {
                            event_log: Log { path: log.clone() },
                        }),
                        config_path: None,
                    };
                    let activity = || Some(AppSessionActivity::from_counts(1, 2, 0));
                    for pass in 0..2 {
                        let map = if stored {
                            server
                                .context_map_snapshot_for_session_dir(dir.clone(), activity())
                                .await
                        } else {
                            server.context_map_snapshot(activity()).await
                        };
                        let usage = if stored {
                            context_map::stored_latest_usage(store.clone(), dir.clone(), &log, None)
                        } else {
                            server.context_usage_snapshot().await
                        };
                        let calls = std::mem::take(&mut *store.calls.lock().unwrap());
                        let events: &[&str] = match lane {
                            0 => &["id", "history", "id"],
                            1 => &["id", "fresh", "history", "id"],
                            2 => &["id", "fresh", "id"],
                            3 => &["id"],
                            4 => &["open", "workspace", "fresh", "stored", "id", "location"],
                            5 => &["open", "workspace", "fresh", "id", "location"],
                            _ => unreachable!(),
                        };
                        assert_eq!(&calls, events);
                        let wire = if kind >= 6 && lane != 3 {
                            let err = format!("{:#}", map.unwrap_err());
                            assert_eq!(format!("{:#}", usage.unwrap_err()), err);
                            err
                        } else {
                            let m = map.unwrap();
                            let u = usage.unwrap();
                            assert_eq!(m.session_id, Some(sid));
                            assert_eq!(m.session_dir, (lane != 0).then(|| dir.clone()));
                            assert_eq!(m.workspace_path.as_deref(), Some(root.as_path()));
                            assert_eq!(m.history.messages, if lane == 3 { 0 } else { 2 });
                            assert_eq!(m.latest_usage, u);
                            let expected = if lane != 3 && matches!(kind, 2 | 3 | 5) {
                                match id {
                                    1 => Some(33),
                                    2 => Some(22),
                                    _ => None,
                                }
                            } else {
                                None
                            };
                            assert_eq!(u.as_ref().map(|x| x.estimated_input_tokens), expected);
                            assert_eq!(m.tools.failed, usize::from(expected == Some(33)));
                            let wire = serde_json::to_string(&(m, u)).unwrap();
                            assert!(!wire.contains("do not include"));
                            wire
                        };
                        println!(
                            "TRACE {kind} {id} {lane} {pass} {calls:?} {}",
                            wire.replace(root.to_str().unwrap(), "@root")
                        );
                    }
                }
            }
        }
    }
}
