// Append to packages/git/src/tests.rs in a temporary checkout.
// Also append to packages/git/src/panel.rs:
// #[cfg(test)]
// pub(super) fn arch203_editor(git: &Git) -> Value {
//     git.commit_editor(true, Counts::scan(git.changes.list("entries")))
// }
// Run only tests::commit_readiness_contract with GIT_READINESS_OUT set.
#[test]
fn commit_readiness_contract() {
    use crate::AmendDraft;
    let target = std::env::var_os("GIT_READINESS_OUT").unwrap();
    let mut out = std::io::BufWriter::new(std::fs::File::create(target).unwrap());
    let mut fake = Fake::new();
    let file = |status: &str, staged: Option<&str>, unstaged: Option<&str>| {
        json!({"path":"src/настройки.rs","status":status,"staged":staged,"unstaged":unstaged})
    };
    let entries = [
        vec![],
        vec![file("modified", None, Some("modified"))],
        vec![file("modified", Some("modified"), None)],
        vec![file("untracked", None, Some("untracked"))],
        vec![file("conflict", Some("conflict"), Some("conflict"))],
        vec![file("conflict", Some("conflict"), None)],
        vec![file("modified", None, Some("modified")), file("added", None, Some("added"))],
    ];
    for (phase, draft) in [
        ("off", AmendDraft::Off),
        ("authored", AmendDraft::Authored),
        ("legacy", AmendDraft::LegacyPrefill),
        ("loading", AmendDraft::Loading),
        ("ready", AmendDraft::Ready),
        ("unavailable", AmendDraft::Unavailable),
    ] {
        for (row, entries) in entries.iter().enumerate() {
            for typed in ["", " ", "\t\n", "\u{00a0}", "A", "Сохрани пробелы  ", "Title\n\nBody"] {
                for (signoff, no_verify) in [(false, false), (true, false), (false, true), (true, true)] {
                    fake.git = Git::default();
                    fake.git.update(json!({"entries":entries}));
                    fake.git.message = typed.into();
                    fake.git.draft = draft;
                    fake.git.signoff = signoff;
                    fake.git.no_verify = no_verify;
                    fake.calls.lock().unwrap().clear();
                    let widget = crate::panel::arch203_editor(&fake.git);
                    // Refresh checks based on synthetic status should not change the draft here.
                    let footer = &widget["children"][1]["children"][2];
                    assert_eq!(footer["action"], "commit");
                    let blocked = footer["disabled"].as_bool().unwrap();
                    fake.git.commit(&fake.host, None);
                    if blocked {
                        assert!(fake.git.mutation.is_none());
                        assert_eq!(fake.git.error.as_deref(), footer["hint"].as_str());
                        assert!(fake.calls.lock().unwrap().is_empty());
                    } else {
                        assert!(fake.finish_mutation());
                        let (route, body) = fake.last();
                        assert_eq!(route, "/workspace/commit");
                        assert_eq!(body["amend"], draft != AmendDraft::Off);
                        assert_eq!(body["signoff"], signoff);
                        assert_eq!(body["no_verify"], no_verify);
                        assert_eq!(body["session_dir"], "/s");
                        if !typed.is_empty() {
                            assert_eq!(body["message"], typed);
                        }
                    }
                    writeln!(out, "{}", json!([phase,row,typed,widget,
                        fake.git.error, *fake.calls.lock().unwrap()])).unwrap();
                }
            }
        }
    }
    out.flush().unwrap();
}
