    #[test]
    fn actual_invocation_control_stops_skill_scan_and_preserves_ordinary_reply() {
        use proteus_contracts::{
            contracts::{ExecutionAttribution, ProcessContextProviderInput},
            domain::{AgentTask, new_execution_id},
            process_module::ToolModuleHost,
        };
        use std::{
            sync::{
                Barrier,
                atomic::{AtomicBool, AtomicUsize, Ordering},
            },
            time::Instant,
        };
        struct Running {
            probes: AtomicUsize,
            stop: AtomicBool,
            reached: Barrier,
            stop_on: usize,
        }
        impl Running {
            fn new(stop_on: usize) -> Self {
                Self {
                    probes: AtomicUsize::new(0),
                    stop: AtomicBool::new(false),
                    reached: Barrier::new(2),
                    stop_on,
                }
            }
            fn signal_at_probe(&self) {
                self.reached.wait();
                self.stop.store(true, Ordering::SeqCst);
            }
        }
        impl ModuleInvocation for Running {
            fn id(&self) -> &str { "skill-fixture" }
            fn deadline(&self) -> Option<Instant> { None }
            fn is_cancelled(&self) -> bool {
                let probe = self.probes.fetch_add(1, Ordering::Relaxed) + 1;
                if probe == self.stop_on {
                    self.reached.wait();
                    while !self.stop.load(Ordering::SeqCst) {
                        std::thread::yield_now();
                    }
                }
                self.stop.load(Ordering::SeqCst)
            }
        }
        impl ToolModuleHost for Running {
            fn is_cancelled(&self) -> Result<bool, ProcessModuleError> {
                Ok(ModuleInvocation::is_cancelled(self))
            }
        }
        struct Failing(AtomicUsize);
        impl ToolModuleHost for Failing {
            fn is_cancelled(&self) -> Result<bool, ProcessModuleError> {
                if self.0.fetch_add(1, Ordering::Relaxed) >= 4 {
                    Err(ProcessModuleError::new("fixture probe failed"))
                } else {
                    Ok(false)
                }
            }
        }

        let workspace = tempfile::tempdir().unwrap();
        fs::create_dir(workspace.path().join(".git")).unwrap();
        for i in 0..32 {
            let name = format!("skill-{i:03}");
            let skill = workspace.path().join(".proteus/skills").join(&name).join("SKILL.md");
            fs::create_dir_all(skill.parent().unwrap()).unwrap();
            fs::write(skill, format!("---\nname: {name}\ndescription: Check source\n---\nInstructions\n")).unwrap();
        }
        let request = || ProcessContextProviderRequest {
            input: ProcessContextProviderInput {
                provider_id: PROVIDER_ID.to_owned(),
                task: AgentTask::new("check", workspace.path().to_owned()),
                metadata: Value::Null,
            },
            attribution: ExecutionAttribution::detached(new_execution_id()),
            skills: Default::default(),
        };
        let catalog = || ProcessSkillCatalogInput {
            cwd: workspace.path().to_owned(),
            skills: Default::default(),
        };
        let context = || ToolModuleInvocationContext {
            skills: Default::default(),
            cwd: workspace.path().to_owned(),
            attribution: ExecutionAttribution::detached(new_execution_id()),
            config: Value::Null,
        };
        let call = r#"{"id":"skill-stop","name":"skill","args":{"name":"skill-000"}}"#;
        let provider = SkillsContextProvider;
        let normal = Running::new(usize::MAX);
        let expected = serde_json::to_value(provider.provide(request()).unwrap()).unwrap();
        assert_eq!(
            serde_json::to_value(provider.provide_for_invocation(request(), &normal).unwrap()).unwrap(),
            expected,
        );
        assert!(normal.probes.load(Ordering::Relaxed) > 12);
        for for_catalog in [false, true] {
            let stop = Running::new(12);
            std::thread::scope(|scope| {
                scope.spawn(|| stop.signal_at_probe());
                let error = if for_catalog {
                    provider.skill_catalog_for_invocation(catalog(), &stop).unwrap_err()
                } else {
                    provider.provide_for_invocation(request(), &stop).unwrap_err()
                };
                assert_eq!(error.message, "context provider canceled");
            });
            assert_eq!(stop.probes.load(Ordering::Relaxed), 12);
        }
        let mut stop = Running::new(12);
        std::thread::scope(|scope| {
            // The tool requires &mut host; share its atomic signal with the
            // stopper through a separate reference limited to its state.
            let probe_stop = &stop.stop;
            let reached = &stop.reached;
            scope.spawn(move || {
                reached.wait();
                probe_stop.store(true, Ordering::SeqCst);
            });
            // ToolModuleHost takes &self. A reference wrapper delegates to
            // the same invocation state without competing for &mut access.
            struct Host<'a>(&'a Running);
            impl ToolModuleHost for Host<'_> {
                fn is_cancelled(&self) -> Result<bool, ProcessModuleError> {
                    ToolModuleHost::is_cancelled(self.0)
                }
            }
            let response: Value = serde_json::from_str(
                &SkillTool.invoke_json(call.into(), serde_json::to_string(&context()).unwrap(), &mut Host(&stop)).unwrap()
            ).unwrap();
            assert_eq!(response["ok"], false);
            assert_eq!(response["error"], "skill canceled");
        });
        assert_eq!(stop.probes.load(Ordering::Relaxed), 12);
        let error = SkillTool.invoke_json(call.into(), serde_json::to_string(&context()).unwrap(), &mut Failing(AtomicUsize::new(0))).unwrap_err();
        assert_eq!(error.message, "fixture probe failed");
        let response: Value = serde_json::from_str(&SkillTool.invoke_json(call.into(), serde_json::to_string(&context()).unwrap(), &mut normal).unwrap()).unwrap();
        assert_eq!(response["ok"], true);
        assert_eq!(response["output"], "Instructions");
    }
