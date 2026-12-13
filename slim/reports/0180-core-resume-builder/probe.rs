// Temporary native lab only. Runs in the same module as the original test fixtures.
use crate::contracts::{SessionStorageRequest as Request25, SessionStorageResponse as Response25};

struct Track25 {
    inner: crate::core::StorageService,
    trace: std::sync::Mutex<Vec<&'static str>>,
    fail_read: AtomicBool,
}
impl Track25 {
    fn events(&self) -> Vec<&'static str> {
        std::mem::take(&mut *self.trace.lock().unwrap())
    }
}
#[async_trait]
impl crate::contracts::SessionStorage for Track25 {
    async fn execute(&self, req: Request25) -> Result<Response25> {
        self.inner.execute(req).await
    }
    fn execute_blocking(&self, req: Request25) -> Result<Response25> {
        let what = match &req {
            Request25::OpenSnapshot { .. } => "open",
            Request25::ReleaseSnapshot { .. } => "release",
            Request25::ReadConversation { point: crate::contracts::StorageHistoryPoint::Current, .. } => "read",
            Request25::Open { .. } => "dir",
            _ => "other",
        };
        self.trace.lock().unwrap().push(what);
        if what == "read" && self.fail_read.load(Ordering::SeqCst) {
            anyhow::bail!("ARCH25-read-failure")
        }
        self.inner.execute_blocking(req)
    }
}

#[tokio::test]
async fn arch25_builder_boundaries() {
    let root = tempfile::tempdir().unwrap();
    let workspace = tempfile::tempdir().unwrap();
    let mut store = cold_store(root.path(),workspace.path()).await;
    let probe = Arc::new(Track25 {
        inner: store.storage_service(),
        trace: Default::default(),
        fail_read: AtomicBool::new(false),
    });
    store.service=probe.clone();
    let config = root.path().join("config.toml");
    let builder = || AgentRuntime::builder(AppConfig::default(),root.path().to_owned())
        .with_config_path(Some(&config))
        .with_module_catalog(test_catalog())
        .with_session_storage(probe.clone());
    let file = store.journal_path();
    let before = std::fs::read(&file).unwrap();
    let fresh = AgentRuntime::builder(AppConfig::default(),workspace.path().to_owned())
        .with_module_catalog(test_catalog()).build().unwrap();
    assert!(fresh.session_store().is_none());
    assert!(!*fresh.session.deferred_resume_validation.lock().await);
    assert!(!*fresh.session.session_started.lock().await);
    assert!(fresh.session.history_resident.load(Ordering::SeqCst));
    for count in [0,1,999] {
        let thread = new_thread_id();
        let runtime = builder().resume_from_session_view(store.clone(), 900, count, new_thread_id())
            .with_session_ids(new_session_id(), thread).build().unwrap();
        assert_eq!(runtime.session.thread_id, thread);
        assert_eq!(runtime.session_id(), store.session_id());
        assert_eq!(runtime.services.cwd,store.workspace_path().unwrap());
        assert_eq!(runtime.history_len().await, count);
        assert_eq!(*runtime.session.session_started.lock().await,count > 0);
        assert!(*runtime.session.deferred_resume_validation.lock().await);
        assert!(!runtime.session.history_resident.load(Ordering::SeqCst));
        assert_eq!(runtime.session.history_revision.load(Ordering::SeqCst),900);
        assert_eq!(probe.events(), Vec::<&str>::new());
    }
    let eager = builder().resume_from_session_view(store.clone(), 900, 999, new_thread_id())
        .resume_from_session_dir(store.session_dir(),new_thread_id()).unwrap()
        .build_async().await.unwrap();
    assert_eq!(probe.events(), ["dir","open","read","release"]);
    assert!(*eager.session.deferred_resume_validation.lock().await);
    assert!(*eager.session.session_started.lock().await);
    assert!(eager.session.history_resident.load(Ordering::SeqCst));
    assert_eq!(eager.history_len().await, 1);
    assert_eq!(eager.session.history_revision.load(Ordering::SeqCst),0);
    assert_eq!(message_text_for_test(&eager.history().await.unwrap()[0]),"canonical source");
    assert!(probe.events().is_empty());
    drop(eager);
    let err = builder().with_parent_session_id(new_session_id())
        .resume_from_session_store(store.clone(),new_thread_id()).build().err().unwrap();
    assert_eq!(err.to_string(),"parent session can only be set for a new session");
    assert!(probe.events().is_empty());
    probe.fail_read.store(true, Ordering::SeqCst);
    let err = builder().resume_from_session_store(store.clone(),new_thread_id())
        .build().err().unwrap();
    assert_eq!(format!("{err:#}"), "ARCH25-read-failure");
    assert_eq!(probe.events(),["open","read","release"]);
    let runtime = builder().resume_from_session_view(store.clone(), 0, 0, new_thread_id()).build().unwrap();
    assert!(probe.events().is_empty());
    assert_eq!(format!("{:#}",runtime.history().await.unwrap_err()), "ARCH25-read-failure");
    assert_eq!(probe.events(), ["open","read","release"]);
    assert_eq!(std::fs::read(&file).unwrap(),before);
    assert!(*runtime.session.deferred_resume_validation.lock().await);
    probe.fail_read.store(false, Ordering::SeqCst);
    let stale = cached_runtime(store.clone(),&config).await;
    assert!(stale.session.history_resident.load(Ordering::SeqCst));
    assert_eq!(stale.session.history_count.load(Ordering::SeqCst),1);
    assert_eq!(stale.session.history_revision.load(Ordering::SeqCst),900);
    assert!(*stale.session.session_started.lock().await);
    assert!(*stale.session.deferred_resume_validation.lock().await);
    assert!(stale.session.model_context.lock().await.snapshot().is_empty());
    assert!(probe.events().is_empty());
    assert_eq!(std::fs::read(&file).unwrap(),before);
    eprintln!("ARCH25: fresh; lazy 0/1/999; view->dir; parent conflict; eager read error; lazy read error; stale resident passed");
}

#[tokio::test]
async fn arch25_restart_process() {
    if let Ok(root) = std::env::var("ARCH25_FIXTURE") {
        let root = std::path::PathBuf::from(root);
        let workspace = root.join("project");
        let config = root.join("config.toml");
        let step: usize=std::env::var("ARCH25_STEP").unwrap().parse().unwrap();
        let storage = crate::test_support::storage(&workspace);
        let builder = AgentRuntime::builder(AppConfig::default(),workspace.clone())
            .with_config_path(Some(&config))
            .with_module_catalog(test_catalog())
            .with_session_storage(storage.clone());
        let marker = root.join("session");
        let old = if step==0 { None } else {
            Some(SessionStore::open(storage,std::fs::read_to_string(&marker).unwrap().into()).unwrap())
        };
        let before = old.as_ref().map(|s| s.conversation_snapshot().unwrap());
        let runtime = match step {
            0 => builder,
            1 | 3 => builder.resume_from_session_dir(old.as_ref().unwrap().session_dir(),new_thread_id()).unwrap(),
            _ => builder.resume_from_session_view(old.clone().unwrap(), before.as_ref().unwrap().revision, step*2, new_thread_id()),
        }.build_async().await.unwrap();
        assert_eq!(*runtime.session.deferred_resume_validation.lock().await,step!=0);
        assert_eq!(*runtime.session.session_started.lock().await,step!=0);
        assert_eq!(runtime.session.history_resident.load(Ordering::SeqCst),step!=2);
        assert_eq!(runtime.history_len().await,step*2);
        if let Some(old)=&old {
            assert_eq!(runtime.session_id(),old.session_id());
            assert_eq!(runtime.session_dir().unwrap(),old.session_dir());
            assert_eq!(runtime.history().await.unwrap(),before.as_ref().unwrap().messages);
            assert!(!before.as_ref().unwrap().model_context.is_empty());
        } else {
            std::fs::write(&marker, runtime.session_dir().unwrap().to_str().unwrap()).unwrap();
        }
        let input=format!("cold-resume-{step}");
        replace_workflow_for_test(&runtime, Arc::new(ModelCallingWorkflow)).await;
        runtime.run(input.clone()).await.unwrap();
        assert!(!*runtime.session.deferred_resume_validation.lock().await);
        assert!(!runtime.session.history_resident.load(Ordering::SeqCst));
        assert!(runtime.session.history.lock().await.is_empty());
        let after=runtime.conversation_snapshot().await.unwrap();
        assert_eq!(after.messages.len(),(step+1)*2);
        if let Some(before)=before {
            assert!(after.messages.starts_with(&before.messages));
            assert!(after.model_context.starts_with(&before.model_context));
            assert!(after.revision>before.revision);
        }
        assert_eq!(message_text_for_test(&after.messages[step*2]),input);
        assert!(!after.model_context.is_empty());
        eprintln!("ARCH25 child {}: step {step}: {} messages, {} observations",std::process::id(),after.messages.len(),after.model_context.len());
        return;
    }
    let root=tempfile::tempdir().unwrap();
    std::fs::create_dir(root.path().join("project")).unwrap();
    for step in 0..4 {
        let out=std::process::Command::new(std::env::current_exe().unwrap())
            .args(["arch25_restart_process","--test-threads=1","--nocapture"])
            .env("ARCH25_FIXTURE",root.path())
            .env("ARCH25_STEP",step.to_string())
            .output().unwrap();
        let logged = String::from_utf8_lossy(&out.stderr);
        eprintln!("{logged}");
        assert!(out.status.success() && logged.contains("ARCH25 child"),"{:?}",String::from_utf8_lossy(&out.stdout));
    }
}
