from pathlib import Path
import subprocess
d=Path('/tmp/tui-execute-copy');s=(d/'execute.rs').read_text()
s=s.replace('''#[derive(Clone, Copy)]
enum Draw''','''/// A clipboard action owns only what cannot safely remain borrowed.
/// The live code already has an immutable owner; retain it just for the action
/// instead of cloning its entire contents or holding a snapshot borrow.
enum CopyText<'a> {
    Borrowed(&'a str),
    Shared(Rc<String>),
    Owned(String),
}

impl CopyText<'_> {
    fn as_str(&self) -> &str {
        match self {
            Self::Borrowed(text) => text,
            Self::Shared(text) => text.as_str(),
            Self::Owned(text) => text.as_str(),
        }
    }
}

#[derive(Clone, Copy)]
enum Draw''',1)
s=s.replace("fn copy_text(&self, kind: Copied) -> Option<Cow<'_, str>>","fn copy_text(&self, kind: Copied) -> Option<CopyText<'_>>",1)
s=s.replace('.map(Cow::Borrowed);\n        }\n        let snapshot', '.map(CopyText::Borrowed);\n        }\n        let snapshot',1)
s=s.replace('''            Copied::Code => snapshot.code.as_deref().cloned(),
            Copied::Output => snapshot.cleaned_output(),
        }
        .map(Cow::Owned)''','''            Copied::Code => snapshot.code.clone().map(CopyText::Shared),
            Copied::Output => snapshot.cleaned_output().map(CopyText::Owned),
        }''',1)
s=s.replace('crate::features::selection::put(&tui.app, &text)','crate::features::selection::put(&tui.app, text.as_str())',1)
test='''    #[test]
    fn execute_copy_retains_the_exact_code_owner_without_a_snapshot_borrow() {
        let code = Rc::new("const a = 'α';\\r\\n".repeat(20_000));
        let live = Live {
            snapshot: RefCell::new(Some(Snapshot {
                code: Some(code.clone()),
                output: Some(" \\u{1b}[32mresult\\u{1b}[0m \\n".into()),
                phase: Phase::Finished { failed: false, completed: true, took_ms: None },
            })),
            given: None,
            back: None,
            copied: Cell::new(None),
            draw: RefCell::default(),
        };
        let copied = live.copy_text(Copied::Code).unwrap();
        assert_eq!(copied.as_str().as_ptr(), code.as_ptr());
        assert_eq!(copied.as_str(), code.as_str());
        // A callback may refresh the snapshot while the copy action retains
        // the exact pre-callback text; no cell borrow may remain across it.
        live.snapshot.borrow_mut().as_mut().unwrap().code = Some(Rc::new("updated".into()));
        assert_eq!(copied.as_str(), code.as_str());
        assert_eq!(live.copy_text(Copied::Code).unwrap().as_str(), "updated");
        drop(copied);
        assert_eq!(Rc::strong_count(&code), 1);
        assert_eq!(live.copy_text(Copied::Output).unwrap().as_str(), "result");
        live.snapshot.borrow_mut().take();
        assert!(live.copy_text(Copied::Code).is_none());
        assert!(live.copy_text(Copied::Output).is_none());
    }

'''
s=s.replace('    #[test]\n    fn execute_refresh_keeps_only_the_exact_code_owner()',test+'    #[test]\n    fn execute_refresh_keeps_only_the_exact_code_owner()',1)
t=(d/'tools.rs').read_text()
integration='''#[test]
fn execute_dialog_copies_the_exact_code_and_cleaned_output() {
    let sink = opencode_tui::features::links::testing::capture();
    let code = "const a = 'α';\\r\\n".repeat(4096);
    let output = " \\u{1b}[32mresult\\u{1b}[0m \\n";
    let messages = turn(vec![timed(
        "c1",
        "execute",
        completed(json!({ "code": code }), output, json!({ "toolCalls": [] })),
    )]);
    let h = open(120, 40, messages, Vec::new());
    h.wait_for("✓ execute");
    let (x, y) = h.find("✓ execute");
    h.app.click(x + 2, y);
    h.app.advance(Duration::from_millis(1));
    h.wait_for_all(&["Completed", "copy code", "copy output"]);
    h.app.press("c");
    assert_eq!(sink.0.copied.borrow().last().map(String::as_str), Some(code.as_str()));
    h.app.press("o");
    assert_eq!(sink.0.copied.borrow().last().map(String::as_str), Some("result"));
}

'''
t=t.replace('/// The dialog\'s scroll box is as tall as the code',integration+'/// The dialog\'s scroll box is as tall as the code',1)
for name,x,p in [('execute.rs',s,'packages/cli-rs/crates/tui/src/dialogs/execute.rs'),('tools.rs',t,'packages/cli-rs/crates/tui/tests/all/tools.rs')]:
 old=d/name;new=d/(name+'.new');new.write_text(x)
 out=subprocess.run(['git','diff','--no-index','--',str(old),str(new)],capture_output=True,text=True).stdout.splitlines(True)
 ob=subprocess.check_output(['git','hash-object',str(old)],text=True).strip();nb=subprocess.check_output(['git','hash-object',str(new)],text=True).strip()
 out[:4]=[f'diff --git a/{p} b/{p}\n',f'index {ob}..{nb} 100644\n',f'--- a/{p}\n',f'+++ b/{p}\n']
 with open(d/'candidate.patch','w' if name=='execute.rs' else 'a')as f:f.writelines(out)
