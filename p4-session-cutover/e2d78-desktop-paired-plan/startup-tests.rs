#[cfg(test)]
mod activation_tests {
    use super::*;
    use crate::{APP_ID, preferences::tab_stamps::durable::PilotStartup, tabs::{TabLayout, Edge, PaneId}, ui::AdmittedCatalogSelection};
    use std::{collections::VecDeque, ffi::OsStr, fs, sync::{Arc,Mutex}};

    struct Rig {
        dir: PathBuf,
        custody: Option<Rc<PilotWriter>>,
        window: Uuid,
        opts: LaunchOptions,
        namespace:TabWorkspace,
        stamp: AdmittedCatalogSelection,
        binary:PathBuf,
    }

    impl Rig {
        fn new() -> Self {
            let dir = std::env::temp_dir().join(format!("e74-activation-{}",Uuid::new_v4()));
            fs::create_dir(&dir).unwrap();
            let dir = fs::canonicalize(dir).unwrap();
            let app = dir.join(APP_ID);
            let workspace = dir.join("workspace");
            let binary=dir.join("pinned-core");
            let window=Uuid::new_v4();
            fs::create_dir(&workspace).unwrap();
            fs::create_dir_all(app.join(format!("restore-pilot-{window}"))).unwrap();
            let profile=dir.join("isolated.toml").to_string_lossy().into_owned();
            let opts=LaunchOptions{target:Target::Spawn{profile:Some(profile.clone())},agent:AgentKind::Proteus,startup:StartupIntent::Restore,workspace:workspace.clone()};
            let namespace=TabWorkspace{workspace:workspace.clone(),profile:Some(profile.clone())};
            let custody=PilotWriter::claim(PilotStartup { prefs:app.join("preferences.json"),expected_xdg:dir.clone(),expected_workspace:workspace.clone(),expected_profile:profile,window }).unwrap();
            let stamp=AdmittedCatalogSelection(SavedProteusSelection{workspace,session_dir:"/sessions//original".into(),session_id:Uuid::from_u128(78)});
            Self{dir,custody: Some(custody),window,opts,namespace,stamp,binary}
        }
        fn writer(&self) -> &Rc<PilotWriter> { self.custody.as_ref().unwrap() }
        fn claim(&self) -> Result<Rc<PilotWriter>> {
            PilotWriter::claim(PilotStartup {
                prefs: self.dir.join(APP_ID).join("preferences.json"),
                expected_xdg: self.dir.clone(),
                expected_workspace: self.namespace.workspace.clone(),
                expected_profile: self.namespace.profile.clone().unwrap(),
                window: self.window,
            })
        }
        fn prefs(&self) -> Preferences {
            let key="chat:/sessions//original";
            let mut tabs=ChatSpaces::default();
            let mut layout=TabLayout::default();
            layout.open(key, |_|false);
            tabs.set_active(Some(key),layout);
            Preferences {tabs,tabs_workspace:Some(self.namespace.clone())}
        }
        fn prepare(&self, p:&Preferences, opts:&LaunchOptions)->Result<(Plan,Handshake)> {
            self.prepare_pass(p, opts, PilotPass::ConfirmOnly)
        }
        fn prepare_pass(&self, p:&Preferences, opts:&LaunchOptions, pass:PilotPass)->Result<(Plan,Handshake)> {
            Plan::prepare(ExplicitPilot{custody:self.writer().clone(),logical_window:self.window,paired_binary:&self.binary,pass}, opts,p,"synthetic-token")
        }
        fn publish(&self)->Uuid {
            let pending=self.writer().block_before_change(&self.namespace,self.window).unwrap();
            let epoch=pending.epoch();
            pending.publish_from(self.namespace.clone(),self.window,1,&self.prefs().tabs,|_,_,_,_|Some(&self.stamp)).unwrap();
            epoch
        }
    }
    impl Drop for Rig {
        fn drop(&mut self){fs::remove_dir_all(&self.dir).unwrap();}
    }

    struct Tree(VecDeque<Result<ReapState>>);
    impl OwnedReaper for Tree {
        fn stop_and_verify(&mut self) -> Result<ReapState> {
            self.0.pop_front().expect("unexpected second shutdown")
        }
    }
    fn tree() -> Tree {
        Tree(VecDeque::from([
            Ok(ReapState::Pending),
            Err(anyhow::anyhow!("leader gone; cannot yet attest whole tree")),
            Ok(ReapState::OwnedTreeReaped),
        ]))
    }
    fn fake_launch(r:bool, seen:Arc<Mutex<Vec<SavedProteusSelection>>>) -> impl FnOnce(Command)->LaunchOutcome<Tree> {
        move |_| LaunchOutcome::Ready {api: Api(r,seen), reaper: tree()}
    }
    fn finish<P: OwnedReaper>(plan:Plan, reply:NeutralReply<P>, prefs:Result<&Preferences>) -> Finish<P>{
        match plan.finish(reply,prefs) { Ok(outcome)=>outcome, Err(_)=>panic!("wrong ticket") }
    }
    fn require_refusal(outcome: Finish<Tree>) -> ShutdownPending<Tree> {
        let Finish::RefusedOwned(pending) = outcome else { panic!("no owned refusal") };
        assert!(pending.refusal.is_some()); pending
    }
    fn prove_release(r:&Rig, mut pending: ShutdownPending<Tree>) {
        assert!(r.claim().is_err());
        assert_eq!(pending.poll_reaped().unwrap(),ReapState::Pending);
        assert!(r.claim().is_err());
        assert!(pending.poll_reaped().is_err());
        assert!(r.claim().is_err());
        assert_eq!(pending.poll_reaped().unwrap(),ReapState::OwnedTreeReaped);
        assert!(r.claim().is_ok());
        assert_eq!(pending.poll_reaped().unwrap(),ReapState::OwnedTreeReaped);
    }

    #[test]
    fn admitted_activation_argv_is_neutral_and_one_exact_resume_is_used() {
        let mut r=Rig::new(); r.publish();
        let (plan,send)=r.prepare(&r.prefs(),&r.opts).unwrap();
        let args:Vec<_>=send.command.get_args().collect();
        let expected=[
            OsStr::new("--config"),OsStr::new(r.namespace.profile.as_ref().unwrap()),
            OsStr::new("--cwd"),r.namespace.workspace.as_os_str(),OsStr::new("--workspace-only"),
            OsStr::new("--workspace-confirmed-reads"), OsStr::new("server"),OsStr::new("http"),OsStr::new("--host"),OsStr::new("127.0.0.1"),
            OsStr::new("--port"),OsStr::new("0"),OsStr::new("--token"),OsStr::new("synthetic-token"),OsStr::new("--ready-stdout")
        ];
        assert_eq!(&args,&expected);assert_eq!(send.command.get_program(),r.binary.as_os_str());
        assert!(send.command.get_envs().any(|(name,value)|name=="PROTEUS_HTTP_PREFERRED_SESSION" && value.is_none()));
        let seen=Arc::new(Mutex::new(Vec::new()));
        let ack=send.open_once(fake_launch(true,seen.clone()));
        let Finish::Admitted(visible)=finish(plan,ack,Ok(&r.prefs())) else {panic!("not admitted")};
        assert_eq!(visible.opened.selection(),&r.stamp.0);
        assert_eq!(*seen.lock().unwrap(),vec![r.stamp.0.clone()]);
        drop(r.custody.take());
        prove_release(&r,visible.into_shutdown());
    }

    #[test]
    fn admitted_activation_explicit_write_pass_only_arms_exact_snapshot() {
        let r = Rig::new();
        r.publish();
        let prefs = r.prefs();
        for (alias, id) in [
            (PathBuf::from("/sessions/original"), r.stamp.0.session_id),
            (r.stamp.0.session_dir.clone(), Uuid::from_u128(79)),
            (r.stamp.0.session_dir.clone(), Uuid::nil()),
        ] {
            assert!(r.prepare_pass(&prefs, &r.opts, PilotPass::WriteOnce {
                expected_alias:alias, expected_id:id,
            }).is_err());
        }
        let (plan, handshake) = r.prepare_pass(&prefs, &r.opts, PilotPass::WriteOnce {
            expected_alias:r.stamp.0.session_dir.clone(),
            expected_id:r.stamp.0.session_id,
        }).unwrap();
        let args: Vec<_> = handshake.command.get_args().collect();
        let id = r.stamp.0.session_id.to_string();
        assert_eq!(&args[4..10], &[
            OsStr::new("--workspace-only"),
            OsStr::new("--workspace-confirmed-reads"),
            OsStr::new("--workspace-confirmed-text-once"),
            r.stamp.0.session_dir.as_os_str(),
            OsStr::new("--workspace-confirmed-text-uuid"),
            OsStr::new(&id),
        ]);
        assert!(matches!(
            finish(plan, handshake.cancel_before_start::<Tree>(), Ok(&prefs)),
            Finish::RefusedBeforeSpawn(_)
        ));
        let (cold, handshake) = r.prepare(&prefs, &r.opts).unwrap();
        assert!(handshake.command.get_args().any(|v| v=="--workspace-confirmed-reads"));
        assert!(handshake.command.get_args().all(|v| v!="--workspace-confirmed-text-once" && v!="--workspace-confirmed-text-uuid"));
        assert!(matches!(
            finish(cold, handshake.cancel_before_start::<Tree>(), Ok(&prefs)),
            Finish::RefusedBeforeSpawn(_)
        ));
    }

    #[test]
    fn admitted_activation_wrong_ticket_and_same_snapshot_new_epoch_do_not_mount() {
        let mut r=Rig::new();
        let first=r.publish();
        let (plan,send)=r.prepare(&r.prefs(),&r.opts).unwrap();
        let (other,other_send)=r.prepare(&r.prefs(),&r.opts).unwrap();
        let Err(Unmatched {plan, reply})=plan.finish(other_send.cancel_before_start::<Tree>(),Ok(&r.prefs())) else {panic!("wrong reply consumed plan")};
        assert!(matches!(finish(other,reply,Ok(&r.prefs())),Finish::RefusedBeforeSpawn(_)));
        let second=r.publish();assert_ne!(first,second);
        let ack=send.open_once(fake_launch(true,Arc::default()));
        let pending=require_refusal(finish(plan,ack,Ok(&r.prefs())));
        drop(r.custody.take());
        prove_release(&r,pending);
    }

    #[test]
    fn admitted_activation_missing_pending_wrong_scope_attach_or_fresh_never_launch() {
        let r=Rig::new();assert!(r.prepare(&r.prefs(),&r.opts).is_err());
        r.publish();let mut prefs=r.prefs();
        prefs.tabs_workspace.as_mut().unwrap().workspace.push(".");
        assert!(r.prepare(&prefs,&r.opts).is_err());
        let mut changed=r.opts.clone(); changed.startup=StartupIntent::Fresh;
        assert!(r.prepare(&r.prefs(),&changed).is_err());
        changed.startup=StartupIntent::Restore;changed.target=Target::Attach{origin:"local".into(),token:"test".into()};
        assert!(r.prepare(&r.prefs(),&changed).is_err());
        r.writer().block_before_change(&r.namespace,r.window).unwrap();
        assert!(r.prepare(&r.prefs(),&r.opts).is_err());
    }

    #[test]
    fn admitted_activation_backend_rejection_has_no_second_open_and_split_refuses() {
        let mut r=Rig::new(); r.publish();
        let (plan,send)=r.prepare(&r.prefs(),&r.opts).unwrap();
        let seen=Arc::new(Mutex::new(Vec::new()));
        let reply=send.open_once(fake_launch(false,seen.clone()));
        let pending=require_refusal(finish(plan,reply,Ok(&r.prefs())));
        assert_eq!(seen.lock().unwrap().len(),1);
        let mut p=r.prefs();
        let mut l=p.tabs.active_layout().clone();
        l.open("chat:/other", |_| false);
        l.split("chat:/other",PaneId(0),Edge::Right);
        assert_eq!(l.panes().len(), 2);
        let owner=p.tabs.active_root().unwrap().to_owned();p.tabs.set_active(Some(&owner),l);
        assert!(r.prepare(&p,&r.opts).is_err());
        drop(r.custody.take());
        prove_release(&r,pending);
    }

    #[test]
    fn admitted_activation_stop_reaps_failed_ready_child_without_exact_call() {
        let mut r=Rig::new();r.publish();
        let (plan,send)=r.prepare(&r.prefs(),&r.opts).unwrap();
        let reply=send.open_once(|_|LaunchOutcome::FailedAfterSpawn {
            error:anyhow::anyhow!("readiness refused after successful spawn"), reaper:tree(),
        });
        let pending=require_refusal(finish(plan,reply,Ok(&r.prefs())));
        assert!(pending.refusal.as_ref().unwrap().to_string().contains("readiness"));
        drop(r.custody.take());
        prove_release(&r,pending);
    }

    #[test]
    fn admitted_activation_strict_reread_error_has_same_custody_as_success() {
        let mut r=Rig::new();r.publish();
        let (plan,send)=r.prepare(&r.prefs(),&r.opts).unwrap();
        let reply=send.open_once(fake_launch(true,Arc::default()));
        let pending=require_refusal(finish(plan,reply,Err(anyhow::anyhow!("strict reread declined"))));
        drop(r.custody.take());
        prove_release(&r,pending);
    }

    #[test]
    fn admitted_activation_dropped_owned_refusal_never_unlocks_orphan() {
        let mut r=Rig::new();r.publish();
        let (plan,send)=r.prepare(&r.prefs(),&r.opts).unwrap();
        let reply=send.open_once(fake_launch(false,Arc::default()));
        let pending=require_refusal(finish(plan,reply,Ok(&r.prefs())));
        drop(r.custody.take());
        drop(pending);
        assert!(r.claim().is_err());
    }

    #[test]
    fn admitted_activation_explicit_no_child_cancellation_releases_custody() {
        let mut r=Rig::new();r.publish();
        let (plan,send)=r.prepare(&r.prefs(),&r.opts).unwrap();
        drop(r.custody.take());
        assert!(r.claim().is_err());
        assert!(matches!(finish(plan,send.cancel_before_start::<Tree>(),Ok(&r.prefs())),Finish::RefusedBeforeSpawn(_)));
        assert!(r.claim().is_ok());
    }
}
