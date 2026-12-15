#![allow(dead_code)]
extern crate self as proteus_contracts;

mod app_protocol {
    use serde::{Deserialize, Serialize};

    pub mod config;
    pub mod settings;
    pub mod config_builder {
        include!("module-selection.rs");
    }
    include!("activity.rs");
}

mod app_server {
    use super::app_protocol::config::{
        ConfigModel, ConfigReasoning, ConfigSummary, ConfigTool, ModelOption,
    };
    use super::app_protocol::settings::{
        SessionSetting, SessionSettingChoice, SessionSettingControl,
    };
    use super::app_protocol::{AppSessionActivity, AppSessionActivityStatus};
    use serde_json::{Value, json, to_value};
    use std::io::{self, Write};
    use std::sync::atomic::{AtomicU64, Ordering};
    use std::sync::{Arc, Mutex};
    use tokio::sync::Notify;
    use tokio::time::{Duration, timeout};

    mod config_summary {
        use super::{ConfigSummary, Value};
        use std::fmt::Write;
        include!("views.rs");

        pub(super) fn render_for_fixture(summary: &ConfigSummary) -> String {
            render_config_summary(summary, "fixture-surface")
        }
    }
    mod http_view {
        use super::{AppServerHandle, ConfigSummary, HttpAppState};
        include!("http-view.rs");
    }
    mod cached_test {
        use super::ConfigSummary;
        include!("cached-test-call.rs");
        pub(super) async fn invoke(server: &super::AppServerHandle) -> ConfigSummary {
            read_cached(server).await
        }
    }
    use config_summary::{CatalogScope, render_for_fixture};

    #[derive(Debug, Clone, Copy, PartialEq, Eq)]
    enum Gate {
        None,
        Project,
        Rearm,
        Activity,
    }
    #[derive(Clone, Copy)]
    enum Route {
        PublicFull,
        PublicLocal,
        Activity(CatalogScope),
        CachedTest,
        PendingBit,
    }
    fn scope_name(scope: CatalogScope) -> &'static str {
        match scope {
            CatalogScope::All => "all",
            CatalogScope::Active => "active",
            CatalogScope::Cached => "cached",
            CatalogScope::Local => "local",
        }
    }
    impl Route {
        fn name(self) -> &'static str {
            match self {
                Self::PublicFull => "public-full",
                Self::PublicLocal => "public-local",
                Self::Activity(CatalogScope::Local) => "http-local",
                Self::Activity(CatalogScope::Active) => "http-active",
                Self::Activity(CatalogScope::Cached) => "http-cached",
                Self::Activity(CatalogScope::All) => "http-all",
                Self::CachedTest => "cached-test",
                Self::PendingBit => "pending-bit",
            }
        }
        fn wanted_scope(self) -> &'static str {
            match self {
                Self::PublicFull => "all",
                Self::PublicLocal => "local",
                Self::Activity(scope) => scope_name(scope),
                Self::CachedTest | Self::PendingBit => "cached",
            }
        }
        fn rearms(self) -> bool {
            matches!(
                self,
                Self::PublicFull
                    | Self::Activity(
                        CatalogScope::All | CatalogScope::Active | CatalogScope::Cached
                    )
            )
        }
        fn has_activity(self) -> bool {
            matches!(self, Self::Activity(_))
        }
    }

    struct Context {
        generation: AtomicU64,
        pause: Gate,
        latch: Notify,
        events: Mutex<Vec<String>>,
        shape: usize,
    }
    impl Context {
        fn record(&self, event: impl Into<String>) {
            self.events.lock().unwrap().push(event.into());
        }
        fn recorded(&self) -> Vec<String> {
            self.events.lock().unwrap().clone()
        }
        async fn gate(&self, stage: Gate) {
            if self.pause == stage {
                self.latch.notified().await;
            }
        }
    }
    struct AppServerHandle {
        context: Arc<Context>,
    }
    struct HttpAppState;
    impl AppServerHandle {
        // Controlled model/catalog and downstream events; the real owner is
        // unchanged, independently verified, but outside this native build.
        async fn project_config_summary(&self, scope: CatalogScope) -> (ConfigSummary, bool) {
            let generation = self.context.generation.load(Ordering::SeqCst);
            let scope_tag = scope_name(scope);
            self.context
                .record(format!("project:{scope_tag}:begin/{generation}"));
            self.context.gate(Gate::Project).await;
            let shape = self.context.shape;
            let model = (shape % 7 != 0).then(|| {
                let provider = format!("provider {generation}");
                let name =
                    ["normal", "候補 🦀", "model\\:why", "split\nline"][shape % 4].to_owned();
                ConfigModel {
                    label: format!("{provider}/{name}"),
                    provider,
                    name,
                }
            });
            let pending = model.is_some()
                && matches!(scope, CatalogScope::Local | CatalogScope::Cached)
                && shape % 2 == 1;
            let mut summary = ConfigSummary {
                module_epoch: generation,
                profile: format!("fixture-profile-{shape}"),
                config_path: (shape % 2 == 0).then(|| "/synthetic/agent.toml".to_owned()),
                config_files: (0..shape % 4)
                    .map(|i| format!("profile-{i}-β.toml"))
                    .collect(),
                cwd: "/synthetic workspace".into(),
                session_dir: Some("/synthetic session".into()),
                model,
                model_catalog_error: (shape % 3 == 0)
                    .then(|| "fixture catalogue unavailable\nretry".to_owned()),
                model_options: (0..shape % 5)
                    .map(|i| ModelOption {
                        provider: format!("fixture-{generation}-p{i}"),
                        name: format!("m{i}"),
                        hidden: i % 2 == 0,
                        ..Default::default()
                    })
                    .collect(),
                reasoning: ConfigReasoning {
                    enabled: shape % 2 == 0,
                    effort: Some("low".into()),
                    summary: true,
                    budget_tokens: Some(34),
                    ..Default::default()
                },
                session_settings: vec![SessionSetting {
                    id: "org.fixture/reasoning".into(),
                    name: "Fixture session option".into(),
                    category: None,
                    control: if shape % 2 == 0 {
                        SessionSettingControl::Select {
                            value: "short".into(),
                            options: vec![SessionSettingChoice {
                                value: "short".into(),
                                name: "Short".into(),
                                description: None,
                            }],
                        }
                    } else {
                        SessionSettingControl::Unsupported(
                            json!({"type":"unknown_fixture","value":generation}),
                        )
                    },
                }],
                registered_tools: (0..shape % 4)
                    .map(|i| ConfigTool {
                        name: format!("tool-{i}"),
                        source: "fixture".into(),
                        safety: "ReadOnly".into(),
                        description: format!("tool {i}: preserve whitespace é"),
                        ..Default::default()
                    })
                    .collect(),
                tools_enabled: (0..shape % 3).map(|i| format!("read-{i}")).collect(),
                ..Default::default()
            };
            summary.display_text = render_for_fixture(&summary);
            self.context
                .record(format!("project:{scope_tag}:done/{generation}"));
            (summary, pending)
        }
        async fn rearm_idle_worker_retirement(&self) {
            self.context.record("rearm:begin");
            self.context.gate(Gate::Rearm).await;
            self.context.record("rearm:done");
        }
    }
    impl HttpAppState {
        async fn activity_for_server(&self, server: &AppServerHandle) -> AppSessionActivity {
            server.context.record("activity:begin");
            server.context.gate(Gate::Activity).await;
            let generation = server.context.generation.load(Ordering::SeqCst);
            server.context.record(format!("activity:done/{generation}"));
            AppSessionActivity {
                status: if generation % 2 == 0 {
                    AppSessionActivityStatus::Running
                } else {
                    AppSessionActivityStatus::Idle
                },
                running_runs: generation as usize,
                running_run_ids: vec![format!("synthetic-{generation}")],
                pending_approvals: 0,
                pending_user_inputs: 0,
            }
        }
    }
    async fn read_route(route: Route, server: &AppServerHandle) -> Value {
        match route {
            Route::PublicFull => server.config_summary().await,
            Route::PublicLocal => server.local_config_summary().await,
            Route::Activity(scope) => to_value(
                http_view::config_summary_with_activity(&HttpAppState, server, scope).await,
            )
            .unwrap(),
            Route::CachedTest => to_value(cached_test::invoke(server).await).unwrap(),
            Route::PendingBit => {
                let (summary, pending) = server.project_config_summary(CatalogScope::Cached).await;
                json!({"summary": summary,"pending": pending})
            }
        }
    }
    fn fixture(shape: usize, pause: Gate) -> Context {
        Context {
            generation: AtomicU64::new(17),
            pause,
            latch: Notify::new(),
            events: Mutex::default(),
            shape,
        }
    }
    fn expected_trace(route: Route, activity_generation: u64) -> Vec<String> {
        let scope = route.wanted_scope();
        let mut trace = vec![
            format!("project:{scope}:begin/17"),
            format!("project:{scope}:done/17"),
        ];
        if route.rearms() {
            trace.extend(["rearm:begin".into(), "rearm:done".into()]);
        }
        if route.has_activity() {
            trace.extend([
                "activity:begin".into(),
                format!("activity:done/{activity_generation}"),
            ]);
        }
        trace
    }
    fn expected_prefix(route: Route, pause: Gate) -> Vec<String> {
        let expected = expected_trace(route, 18);
        let entry = match pause {
            Gate::Project => format!("project:{}:begin/17", route.wanted_scope()),
            Gate::Rearm => "rearm:begin".to_owned(),
            Gate::Activity => "activity:begin".to_owned(),
            Gate::None => unreachable!(),
        };
        let end = expected.iter().position(|x| *x == entry).unwrap() + 1;
        expected[..end].to_vec()
    }
    async fn check_once(route: Route, shape: usize, pause: Gate) -> (Value, Vec<String>) {
        let context = Arc::new(fixture(shape, pause));
        let server = AppServerHandle {
            context: context.clone(),
        };
        let mut action = std::pin::pin!(read_route(route, &server));
        if pause != Gate::None {
            tokio::select! {
                biased;
                _=&mut action=>panic!("configured test pause skipped"),
                _=std::future::ready(())=>(),
            }
            assert_eq!(
                context.recorded(),
                expected_prefix(route, pause),
                "view effect order at pause"
            );
            context.generation.store(18, Ordering::SeqCst);
            context.latch.notify_one();
        }
        let result = action.await;
        let trace = context.recorded();
        let summary = if matches!(route, Route::PendingBit) {
            assert_eq!(result["pending"], shape % 7 != 0 && shape % 2 == 1);
            &result["summary"]
        } else {
            &result
        };
        let dto: ConfigSummary = serde_json::from_value(summary.clone()).unwrap();
        assert_eq!(
            dto.module_epoch, 17,
            "projection changed its captured epoch"
        );
        assert!(
            dto.display_text
                .contains(&format!("profile: fixture-profile-{shape}"))
        );
        assert_eq!(dto.model_catalog_error.is_some(), shape % 3 == 0);
        assert_eq!(dto.model.is_some(), shape % 7 != 0);
        assert_eq!(dto.activity.is_some(), route.has_activity());
        let activity_generation = if pause == Gate::None { 17 } else { 18 };
        if let Some(activity) = dto.activity {
            assert_eq!(
                activity.running_run_ids,
                [format!("synthetic-{activity_generation}")]
            );
        }
        assert_eq!(
            trace,
            expected_trace(route, activity_generation),
            "view effect order"
        );
        (result, trace)
    }
    async fn check_drop(route: Route, pause: Gate) -> Vec<String> {
        let context = Arc::new(fixture(11, pause));
        let server = AppServerHandle {
            context: context.clone(),
        };
        {
            let mut action = std::pin::pin!(read_route(route, &server));
            tokio::select! {
                biased;
                _=&mut action=>panic!("configured drop pause skipped"),
                _=std::future::ready(())=>(),
            }
        }
        context.generation.store(18, Ordering::SeqCst);
        context.latch.notify_one();
        tokio::task::yield_now().await;
        let effect = context.recorded();
        assert_eq!(
            effect,
            expected_prefix(route, pause),
            "drop emitted a later effect"
        );
        effect
    }
    fn frame<T: serde::Serialize>(out: &mut impl Write, value: &T) {
        let bytes = serde_json::to_vec(value).unwrap();
        out.write_all(&(bytes.len() as u64).to_be_bytes()).unwrap();
        out.write_all(&bytes).unwrap();
    }
    pub fn run() {
        let runtime = tokio::runtime::Builder::new_current_thread()
            .enable_time()
            .build()
            .unwrap();
        let (total, paused, dropped) = runtime.block_on(async {
            let mut out = io::BufWriter::new(io::stdout().lock());
            let (mut total, mut paused, mut dropped) = (0, 0, 0);
            for route in [
                Route::PublicFull,
                Route::PublicLocal,
                Route::Activity(CatalogScope::All),
                Route::Activity(CatalogScope::Local),
                Route::Activity(CatalogScope::Active),
                Route::Activity(CatalogScope::Cached),
                Route::CachedTest,
                Route::PendingBit,
            ] {
                for pause in [Gate::None, Gate::Project, Gate::Rearm, Gate::Activity] {
                    if (pause == Gate::Rearm && !route.rearms())
                        || (pause == Gate::Activity && !route.has_activity())
                    {
                        continue;
                    }
                    for shape in 0..28 {
                        let proof =
                            timeout(Duration::from_secs(1), check_once(route, shape, pause))
                                .await
                                .expect("view fixture timeout");
                        frame(
                            &mut out,
                            &(route.name(), format!("{pause:?}"), shape, proof),
                        );
                        total += 1;
                        paused += usize::from(pause != Gate::None);
                    }
                    if pause != Gate::None {
                        let proof = check_drop(route, pause).await;
                        frame(&mut out, &(route.name(), format!("drop:{pause:?}"), proof));
                        dropped += 1;
                    }
                }
            }
            out.flush().unwrap();
            (total, paused, dropped)
        });
        eprintln!("view_calls={total} paused={paused} future_drops={dropped}");
    }
}
fn main() {
    app_server::run();
}
