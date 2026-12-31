#[test]
fn canceled_edit_does_not_publish_stage_or_keep_temporary_file() {
    use std::sync::atomic::{AtomicUsize, Ordering};

    struct StopOnProbe {
        probes: AtomicUsize,
        stop_on: usize,
        fail: bool,
    }
    impl ToolModuleHost for StopOnProbe {
        fn is_cancelled(&self) -> Result<bool, ProcessModuleError> {
            let probe = self.probes.fetch_add(1, Ordering::Relaxed) + 1;
            if probe >= self.stop_on && self.fail {
                return Err(ProcessModuleError::new("fixture cancellation probe failed"));
            }
            Ok(probe >= self.stop_on)
        }
    }

    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("edit.txt");
    let context = ToolModuleInvocationContext {
        skills: Default::default(),
        cwd: dir.path().to_path_buf(),
        attribution: ExecutionAttribution::detached(new_execution_id()),
        config: json!({}),
    };
    for (original, old, replacement, stop_on, fail) in [
        ("a".repeat(1024), "a", "z".repeat(4096), 1, false),
        ("a".repeat(1024), "a", "z".repeat(4096), 2, false),
        ("a".repeat(1024), "a", "z".repeat(4096), 3, false),
        ("a".repeat(1024), "a", "z".repeat(4096), 3, true),
        ("abc".to_owned(), "b", "z".to_owned(), 3, false),
        ("ab".repeat(70_000), "ab", "cd".to_owned(), 3, false),
    ] {
        std::fs::write(&path, &original).unwrap();
        let call = json!({
            "id":"edit-stop", "name":"edit_file",
            "args":{"path":"edit.txt","old_string":old,"new_string":replacement,"replace_all":true}
        });
        let mut host = StopOnProbe {
            probes: AtomicUsize::new(0),
            stop_on,
            fail,
        };
        let result = EditFileTool.invoke_json(
            call.to_string(),
            serde_json::to_string(&context).unwrap(),
            &mut host,
        );
        if fail {
            assert_eq!(
                result.unwrap_err().message,
                "fixture cancellation probe failed"
            );
        } else {
            let result: Value = serde_json::from_str(&result.unwrap()).unwrap();
            assert_eq!(result["ok"], false, "{result}");
            assert_eq!(result["error"], "edit_file canceled");
        }
        assert!(host.probes.load(Ordering::Relaxed) >= stop_on);
        assert_eq!(std::fs::read_to_string(&path).unwrap(), original);
        assert_eq!(std::fs::read_dir(dir.path()).unwrap().count(), 1);
    }
    std::fs::write(&path, "abc").unwrap();
    let next = invoke(
        &EditFileTool,
        dir.path(),
        json!({"path":"edit.txt","old_string":"b","new_string":"z"}),
    );
    assert_eq!(next["ok"], true, "{next}");
    assert_eq!(std::fs::read_to_string(&path).unwrap(), "azc");
}
