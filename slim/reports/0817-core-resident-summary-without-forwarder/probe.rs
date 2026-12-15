use anyhow::{Result, anyhow};
use std::{
    borrow::Cow,
    collections::HashMap,
    path::{Path, PathBuf},
    sync::{Arc, Mutex, MutexGuard},
};
use tokio::sync::Notify;
mod domain {
    pub type SessionId = uuid::Uuid;
    #[cfg(test)]
    pub fn new_session_id() -> SessionId {
        uuid::Uuid::new_v4()
    }
}
use domain::SessionId;
mod session_dto {
    include!("session.rs");
}
use session_dto::{AppSessionActivity, AppSessionSummary};
mod history_cursor {
    include!("cursor.rs");
}
use history_cursor::AppTranscriptCursor;
mod preview {
    include!("preview.rs");
}
use preview::TextPreview;

// The actual projection only reads role/text from these rows. The row values,
// state backing and external I/O below are controlled, synthetic fixtures.
#[derive(Clone)]
struct AppTranscriptMessage {
    role: String,
    text: String,
}
struct SessionReadView {
    summary: AppSessionSummary,
    transcript: Vec<AppTranscriptMessage>,
    cursor: Option<AppTranscriptCursor>,
}
#[derive(Clone)]
struct SessionStore {
    directory: PathBuf,
    updated: Option<u64>,
    parent: Option<SessionId>,
    archive_rows: Vec<AppTranscriptMessage>,
    archive_fault: bool,
    trace: Trace,
}
mod core {
    pub(super) use super::SessionStore;
}
impl SessionStore {
    fn session_dir(&self) -> &Path {
        &self.directory
    }
    fn descriptor_updated_at_ms(&self) -> Option<u64> {
        self.updated
    }
    fn parent_session_id(&self) -> Option<SessionId> {
        self.parent
    }
}
#[derive(Clone, Default)]
struct Trace(Arc<Mutex<Vec<String>>>);
impl Trace {
    fn add(&self, record: impl Into<String>) {
        self.0.lock().unwrap().push(record.into());
    }
    fn values(&self) -> Vec<String> {
        self.0.lock().unwrap().clone()
    }
}
#[derive(Clone)]
struct Storage {
    display_only: bool,
    stored_rows: Vec<AppSessionSummary>,
    fault: bool,
    trace: Trace,
}
impl Storage {
    fn supports_display_tail(&self) -> bool {
        self.trace.add(format!("display={}", self.display_only));
        self.display_only
    }
}
fn config_store_root(config: &Path) -> PathBuf {
    config.parent().unwrap().join("session-catalogue")
}
fn list_display_session_summaries(
    service: Storage,
    root: &Path,
    workspace: Option<&Path>,
) -> Result<Vec<AppSessionSummary>> {
    service.trace.add(format!("stored root={} workspace={workspace:?}", root.display()));
    if service.fault {
        return Err(anyhow!("stored catalogue unavailable"));
    }
    Ok(service
        .stored_rows
        .into_iter()
        .filter(|row| workspace.is_none_or(|p| app_server::paths_equal(p, &row.workspace_path)))
        .collect())
}
fn canonical_session_key(path: &Path) -> Cow<'_, Path> {
    if path == Path::new("/session/alias-A") {
        Cow::Borrowed(Path::new("/session/A"))
    } else {
        Cow::Borrowed(path)
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
struct HttpResponse {
    status: u16,
    body: Vec<u8>,
}
struct StatusCode;
impl StatusCode {
    const OK: u16 = 200;
}
fn encoded_json_response(status: u16, body: serde_json::Result<Vec<u8>>) -> HttpResponse {
    HttpResponse { status, body: body.unwrap() }
}

mod app_server {
    use super::*;
    include!("path-utils.rs");
    const ARCHIVED_TRANSCRIPT_TAIL: usize = 50;

    mod read_model {
        use super::*;
        include!("history.rs");
        pub(super) fn transcript_summary_at_revision(
            store: &SessionStore,
            revision: &str,
        ) -> Result<(usize, TextPreview)> {
            store.trace.add(format!("archive {} {revision}", store.directory.display()));
            if store.archive_fault {
                return Err(anyhow!("archived transcript unavailable: {revision}"));
            }
            let mut preview = TextPreview::default();
            preview.observe_rows(preview_rows(&store.archive_rows));
            Ok((store.archive_rows.len(), preview))
        }
    }
    use read_model::CompletedTranscript;
    include!("preview-rows.rs");
    #[derive(Clone)]
    struct Runtime(Option<SessionStore>);
    impl Runtime {
        fn session_store(&self) -> Option<&SessionStore> {
            self.0.as_ref()
        }
    }
    #[derive(Clone)]
    struct AppServerHandle {
        cwd: PathBuf,
        id: SessionId,
        runtime: Runtime,
        events: events::AppEventPublisher,
        fresh_http_session: bool,
        activity: AppSessionActivity,
    }
    impl AppServerHandle {
        fn cwd_path(&self) -> &Path {
            &self.cwd
        }
        fn session_id(&self) -> SessionId {
            self.id
        }
    }
    include!("full-owner.rs");

    #[derive(Default)]
    struct TurnProgress(Vec<AppTranscriptMessage>);
    impl TurnProgress {
        fn snapshot_len(&self) -> usize {
            self.0.len()
        }
        #[cfg(legacy_geometry)]
        fn summary_after(&self, skip: usize) -> (usize, TextPreview) {
            (self.0.len().saturating_sub(skip), self.preview_after(skip))
        }
        fn preview_after(&self, skip: usize) -> TextPreview {
            let mut result = TextPreview::default();
            result.observe_rows(preview_rows(&self.0[skip.min(self.0.len())..]));
            result
        }
    }
    mod events {
        use super::*;
        #[derive(Clone)]
        pub(super) struct AppEventPublisher(Arc<State>);
        struct State {
            view: Mutex<session::SessionView>,
        }
        mod session {
            use super::*;
            #[cfg(not(legacy_geometry))]
            use std::ops::Range;
            pub(super) struct SessionView {
                pub(super) history: std::result::Result<Arc<CompletedTranscript>, Arc<String>>,
                pub(super) progress: TurnProgress,
            }
            include!("fault-owner.rs");
            include!("projection.rs");
        }
        impl AppEventPublisher {
            pub(super) fn new(history: std::result::Result<Arc<CompletedTranscript>, Arc<String>>,
                progress: Vec<AppTranscriptMessage>) -> Self {
                Self(Arc::new(State {
                    view: Mutex::new(session::SessionView { history, progress: TurnProgress(progress) }),
                }))
            }
            pub(super) fn change_history(
                &self,
                history: std::result::Result<Arc<CompletedTranscript>, Arc<String>>,
            ) {
                self.0.view.lock().unwrap().history = history;
            }
        }
    }

    struct Launch {
        config_path: Option<PathBuf>,
    }
    struct Pause {
        entered: Notify,
        acknowledged: Notify,
    }
    struct HttpAppState {
        launch: Launch,
        storage: Option<Storage>,
        session_servers: Arc<tokio::sync::Mutex<HashMap<Arc<Path>, AppServerHandle>>>,
        trace: Trace,
        pause: Option<Arc<Pause>>,
    }
    impl HttpAppState {
        async fn activity_for_server(&self, server: &AppServerHandle) -> AppSessionActivity {
            self.trace.add(format!("activity {}", server.id.as_u128()));
            if server.id.as_u128() == 1 {
                if let Some(pause) = &self.pause {
                    pause.entered.notify_one();
                    pause.acknowledged.notified().await;
                }
            }
            server.activity.clone()
        }
    }

    mod http {
        use super::*;
        mod sessions {
            use super::*;
            use serde::Serializer;
            use std::collections::HashSet;
            include!("catalogue.rs");
            include!("encode.rs");
        }
        pub(super) async fn wire(state: &HttpAppState, workspace: Option<PathBuf>) -> Result<HttpResponse> {
            sessions::session_summaries_response(state, workspace).await
        }
    }

    fn row(user: bool, text: impl Into<String>) -> AppTranscriptMessage {
        AppTranscriptMessage {
            role: (if user { "user" } else { "assistant" }).to_owned(),
            text: text.into(),
        }
    }
    fn projected(
        rows: Vec<AppTranscriptMessage>,
        before: Option<usize>,
        preview: Option<&str>,
        provisional: bool,
    ) -> Arc<CompletedTranscript> {
        Arc::new(CompletedTranscript::from_projection(
            SessionReadView {
                summary: summary("/session/A", 1, "/work", 0, None, preview),
                transcript: rows,
                cursor: before.map(|before| AppTranscriptCursor { revision: "same-source".into(), before, base: None }),
            },
            provisional,
        ))
    }
    fn summary(path: &str, id: u128, workspace: &str, count: usize,
        updated: Option<u64>, preview: Option<&str>) -> AppSessionSummary {
        AppSessionSummary::new(
            path.into(), SessionId::from_u128(id), workspace.into(), count, updated,
            preview.map(str::to_owned),
        )
    }
    fn server(
        id: u128,
        history: std::result::Result<Arc<CompletedTranscript>, Arc<String>>,
        progress: Vec<AppTranscriptMessage>,
        store: Option<SessionStore>,
        fresh: bool,
        workspace: &str,
    ) -> AppServerHandle {
        AppServerHandle {
            cwd: workspace.into(),
            id: SessionId::from_u128(id),
            runtime: Runtime(store),
            events: events::AppEventPublisher::new(history, progress),
            fresh_http_session: fresh,
            activity: AppSessionActivity::from_counts(id as usize, id as usize % 2, 0),
        }
    }
    fn store(path: &str, updated: Option<u64>, trace: &Trace, bad_archive: bool) -> SessionStore {
        SessionStore {
            directory: path.into(),
            updated,
            parent: Some(SessionId::from_u128(17)),
            archive_rows: vec![row(false, " archived fallback "), row(true, " archived user ")],
            archive_fault: bad_archive,
            trace: trace.clone(),
        }
    }

    fn expected_excerpt(rows: &[AppTranscriptMessage]) -> Option<String> {
        rows.iter()
            .filter(|row| row.role == "user")
            .chain(rows)
            .map(|row| row.text.trim())
            .find(|text| !text.is_empty())
            .map(|text| {
                if text.chars().count() > 160 {
                    format!("{}...", text.chars().take(160).collect::<String>())
                } else {
                    text.to_owned()
                }
            })
    }
    fn expected_resident(
        history: &std::result::Result<Arc<CompletedTranscript>, Arc<String>>,
        progress: &[AppTranscriptMessage],
    ) -> (usize, Option<String>) {
        let Ok(history) = history else {
            return (0, None);
        };
        let mut rows = history.messages.clone();
        rows.extend_from_slice(progress);
        if cfg!(unix) && history.cursor.as_ref().is_some_and(|cursor| cursor.before > 0) {
            rows.drain(..rows.len().min(50));
        }
        let preview = if history.provisional {
            None
        } else if let Some(preview) = history.paged_catalog_preview.as_deref() {
            Some(preview.to_owned())
        } else {
            expected_excerpt(&rows)
        };
        (rows.len(), preview)
    }

    pub(super) async fn matrix() {
        let mut count = 0;
        let mut errors = 0;
        let mut display_faults = 0;
        let mut archival = 0;
        for mode in 0..9usize {
            let past = if mode == 4 { 49 } else if mode == 5 || mode == 6 { 50 }
                       else if mode == 7 { 51 } else { 3 };
            let past = (0..past).map(|index| row(index == 1, if index == 1 { " completed user " } else { " bot " })).collect::<Vec<_>>();
            let past = if mode == 8 { Vec::new() } else { past };
            let progress = if mode == 8 {
                Vec::new()
            } else if mode == 4 || mode == 7 {
                vec![row(true, " "), row(false, " live fallback "), row(true, format!(" {} ", "界🙂".repeat(81)))]
            } else if mode == 6 {
                vec![row(true, " ")]
            } else {
                vec![row(true, " live user ")]
            };
            let history = match mode {
                0 => Err(Arc::new("display read failed".to_owned())),
                1 => Ok(projected(past, None, None, true)),
                2 | 8 => Ok(projected(past, None, None, false)),
                3 => Ok(projected(past, Some(0), Some("must not retain"), false)),
                4 => Ok(projected(past, Some(50), Some(" source checked "), false)),
                5 => Ok(projected(past, Some(50), None, true)),
                6 => Ok(projected(past, Some(50), Some("checked but no excerpt while provisional"), true)),
                7 => Ok(projected(past, Some(50), None, false)),
                _ => unreachable!(),
            };
            for flag in 0..256usize {
                let display_only = flag & 1 != 0;
                let current = flag & 2 != 0;
                let fresh = flag & 4 != 0;
                let stored_count = if flag & 8 != 0 { 12 } else { 0 };
                let have_store = flag & 16 != 0;
                let have_cfg = flag & 32 != 0;
                let bad_archive = flag & 64 != 0;
                let far = flag & 128 != 0;
                let trace = Trace::default();
                // Keep one inactive local handle with no store in the same roster;
                // the real catalogue loop must not publish it.
                let inactive = server(3, history.clone(), Vec::new(), None, false, "/work");
                let matched = server(1, history.clone(), progress.clone(), None, false, "/work");
                let c_store = have_store.then(|| store("/session/C", Some(50), &trace, bad_archive));
                let workspace = if far { "/other" } else { "/work" };
                let unmatched = server(2, history.clone(), progress.clone(), c_store,
                    fresh, workspace);
                let stored_failure = (flag % 53) == 37;
                let stored = vec![
                    summary("/session/alias-A", 1, "/work", stored_count, Some(70), Some("stored A")),
                    summary("/session/E", 5, "/work", 83, Some(50), Some("stored E")),
                    summary("/session/F", 6, "/other", 81, None, Some("other")),
                ];
                let state = HttpAppState {
                    launch: Launch { config_path: have_cfg.then(|| "/profile/config.toml".into()) },
                    storage: Some(Storage {
                        display_only, stored_rows: stored.clone(), fault: stored_failure, trace: trace.clone(),
                    }),
                    session_servers: Arc::new(tokio::sync::Mutex::new(HashMap::from([
                        (Arc::from(Path::new("/session/A")), matched.clone()),
                        (Arc::from(Path::new("/session/C")), unmatched.clone()),
                        (Arc::from(Path::new("/session/D")), inactive),
                    ]))),
                    trace: trace.clone(),
                    pause: None,
                };
                let actual = http::wire(&state, current.then(|| "/work".into())).await
                    .map_err(|e| format!("{e:#}"));
                let mut events = vec![format!("display={display_only}")];
                let mut expected = vec![];
                if have_cfg {
                    let selector = if current { "Some(\"/work\")" } else { "None" };
                    events.push(format!("stored root=/profile/session-catalogue workspace={selector}"));
                    if stored_failure {
                        assert_eq!(actual.unwrap_err(), "stored catalogue unavailable", "stored failure");
                        assert_eq!(trace.values(), events);
                        println!("{mode}:{flag}:{}:{}", serde_json::to_string(&events).unwrap(), "stored catalogue unavailable");
                        count += 1;
                        errors += 1;
                        continue;
                    }
                    events.push("activity 1".into());
                    let mut matched_row = stored[0].clone().with_activity(matched.activity.clone());
                    if display_only && stored_count == 0 {
                        (matched_row.message_count, matched_row.preview) = expected_resident(&history, &progress);
                        display_faults += usize::from(history.is_err());
                    }
                    expected.extend([matched_row, stored[1].clone()]);
                    if !current {
                        expected.push(stored[2].clone());
                    }
                }
                let (resident_count, resident_preview) = expected_resident(&history, &progress);
                let mut failure = None;
                if have_store && (!current || !far) && (!fresh || resident_count > 0) {
                    events.push("activity 2".into());
                    let mut row = summary("/session/C", 2, workspace, resident_count, Some(50),
                        resident_preview.as_deref()).with_activity(unmatched.activity);
                    row.parent_session_id = Some(SessionId::from_u128(17));
                    if !display_only {
                        match &history {
                            Err(e) => failure = Some(e.as_str()),
                            Ok(h) => {
                                let mut all_rows = h.messages.clone();
                                all_rows.extend_from_slice(&progress);
                                if cfg!(unix) && h.cursor.as_ref().is_some_and(|c| c.before > 0) {
                                    events.push("archive /session/C same-source".into());
                                    archival += 1;
                                    all_rows.drain(..50.min(all_rows.len()));
                                    if bad_archive {
                                        failure = Some("archived transcript unavailable: same-source");
                                    } else {
                                        all_rows.splice(0..0, [super::app_server::row(false, " archived fallback "),
                                            super::app_server::row(true, " archived user ")]);
                                    }
                                }
                                row.message_count = all_rows.len();
                                row.preview = expected_excerpt(&all_rows);
                            }
                        }
                    } else {
                        display_faults += usize::from(history.is_err());
                    }
                    expected.push(row);
                }
                assert_eq!(trace.values(), events, "catalogue effect order {mode}:{flag}");
                let serialized = if let Some(failure) = failure {
                    assert_eq!(actual.unwrap_err(), failure, "strict full summary fault {mode}:{flag}");
                    errors += 1;
                    failure.to_owned()
                } else {
                    expected.sort_by(|a,b| (b.updated_at_ms, &b.session_dir).cmp(&(a.updated_at_ms, &a.session_dir)));
                    let response = actual.unwrap();
                    assert_eq!(response.status, 200);
                    let rows: Vec<AppSessionSummary> = serde_json::from_slice(&response.body).unwrap();
                    assert_eq!(rows, expected, "advisory catalogue rows {mode}:{flag}");
                    String::from_utf8(response.body).unwrap()
                };
                println!("{mode}:{flag}:{}:{serialized}", serde_json::to_string(&events).unwrap());
                count += 1;
            }
        }
        eprintln!("catalogue={count} strict_or_storage_errors={errors} advisory_default_faults={display_faults} archive_reads={archival}");
    }

    pub(super) async fn sequenced() {
        // The roster must be sampled once. A concurrent change while awaiting
        // activity may replace history but must not replace the sampled handle.
        for after_fault in [false, true] {
            let trace = Trace::default();
            let pause = Arc::new(Pause { entered: Notify::new(), acknowledged: Notify::new() });
            let owner = server(1, Ok(projected(vec![row(true, "before await")], None, None, false)),
                vec![], None, false, "/work");
            let state = Arc::new(HttpAppState {
                launch: Launch { config_path: Some("/profile/config.toml".into()) },
                storage: Some(Storage { display_only: true,
                    stored_rows: vec![summary("/session/alias-A", 1, "/work", 0, None, None)],
                    fault: false, trace: trace.clone() }),
                session_servers: Arc::new(tokio::sync::Mutex::new(HashMap::from([
                    (Arc::from(Path::new("/session/A")), owner.clone()),
                ]))),
                trace: trace.clone(),
                pause: Some(pause.clone()),
            });
            let task = tokio::spawn({
                let state = state.clone();
                async move { http::wire(&state, Some("/work".into())).await.unwrap() }
            });
            tokio::time::timeout(std::time::Duration::from_secs(2),pause.entered.notified()).await.unwrap();
            let expected = if after_fault {
                owner.events.change_history(Err(Arc::new("fault after await".into())));
                (0, None)
            } else {
                owner.events.change_history(Ok(projected(vec![row(true, "after await")], None, None, false)));
                (1, Some("after await"))
            };
            let wrong = server(9, Ok(projected(vec![row(true, "different handle")], None, None, false)),
                vec![], None, false, "/work");
            state.session_servers.try_lock().expect("roster lock is not held across activity")
                .insert(Arc::from(Path::new("/session/A")), wrong);
            pause.acknowledged.notify_one();
            let response = task.await.unwrap();
            let rows: Vec<AppSessionSummary> = serde_json::from_slice(&response.body).unwrap();
            assert_eq!(rows.len(), 1);
            assert_eq!((rows[0].message_count, rows[0].preview.as_deref()), expected, "view sampled after activity");
            assert_eq!(rows[0].activity.as_ref(), Some(&owner.activity));
            println!("paused:{after_fault}:{}:{}", serde_json::to_string(&trace.values()).unwrap(),
                String::from_utf8(response.body).unwrap());
        }
        eprintln!("paused interleavings=2");
    }
}

#[test]
fn streaming_preview_matches_borrowed_rows_with_long_unicode() {
    let long = " á界🙂 ".repeat(200);
    let rows = [(false," fallback "), (true, "  "), (true, long.as_str()), (true, "late")];
    let expected=preview::from_text_rows(&rows,|row| row.0,|row| row.1);
    assert_eq!(expected, preview::from_text_row_iter(rows.iter(),|row| row.0,|row| row.1));
    let mut state=TextPreview::default();
    state.observe_rows(rows);
    assert_eq!(state.finish(),expected);
}
fn main() {
    if cfg!(not(test)) {
        // Keep borrowed helpers exercised (through distinct interfaces) in
        // the executable too; this does not affect the catalogue wire matrix.
        let one=[(true,"first")];
        assert_eq!(preview::from_text_rows(&one,|r|r.0,|r|r.1).as_deref(),Some("first"));
        assert_eq!(session_dto::AppSessionActivityStatus::Idle.as_str(),"idle");
        assert!(AppSessionActivity::from_running_run_ids(Vec::new(),0,0).is_idle());
    }
    tokio::runtime::Builder::new_current_thread().enable_all().build().unwrap().block_on(async {
        app_server::matrix().await;
        app_server::sequenced().await;
    });
}
