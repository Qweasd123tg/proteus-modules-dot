//! Standalone verification fixture. Stock and candidate are the exact Rust
//! modules and their own tests. Diff is the unmodified Desktop diff crate.
#![allow(dead_code)]

#[path = "after/mod.rs"]
mod after;
#[path = "before/mod.rs"]
mod before;
#[path = "diff/lib.rs"]
mod diff;

use serde_json::json;

fn check_counts(patch: &str, expected: Option<(usize, usize)>) {
    let files = before::patch_files(patch);
    let full = (!files.is_empty()).then(|| before::patch_stats(&files));
    assert_eq!(full, expected, "stock full: {patch:?}");
    assert_eq!(
        before::patch_line_stats(patch),
        expected,
        "stock compact: {patch:?}"
    );
    assert_eq!(
        after::patch_line_stats(patch),
        expected,
        "candidate: {patch:?}"
    );
}

#[test]
fn ab_patch_envelopes() {
    // The tokens have independent labels, NOT determined by any parser.
    #[derive(Clone, Copy)]
    enum Tag {
        Start,
        Plus,
        Minus,
        Skip,
    }
    use Tag::{Minus, Plus, Skip, Start};
    let tokens = [
        ("*** Begin Patch", Skip),
        ("*** End Patch", Skip),
        ("*** Add File: ", Start),
        ("*** Update File: файл.rs", Start),
        ("*** Delete File: gone", Start),
        ("*** Move to: next", Skip),
        ("*** Move to: ", Skip),
        ("*** Add File:", Skip),
        ("+added", Plus),
        ("-removed", Minus),
        ("@@ -1 +1 @@", Skip),
        (" context", Skip),
        ("", Skip),
    ];
    let mut exercised = 0;
    for mut code in 0..tokens.len().pow(4) {
        let mut expected = None;
        let lines: [&str; 4] = std::array::from_fn(|_| {
            let (src, effect) = tokens[code % tokens.len()];
            code /= tokens.len();
            match (effect, &mut expected) {
                (Start, slot) => {
                    slot.get_or_insert((0usize, 0usize));
                }
                (Plus, Some((n, _))) => *n += 1,
                (Minus, Some((_, n))) => *n += 1,
                _ => {}
            }
            src
        });
        for ending in ["\n", "\r\n"] {
            let mut patch = lines.join(ending);
            check_counts(&patch, expected);
            patch.push_str(ending);
            check_counts(&patch, expected);
            exercised += 2;
        }
    }
    assert_eq!(exercised, 114244);
    for (patch, expected) in [
        ("", None),
        ("*** Add File:\n+not a header", None),
        ("*** Add File: \r", Some((0, 0))),
        ("\u{feff}*** Add File: a\n+ignored", None),
        (" *** Add File: b\n-nothing", None),
        (
            "*** Update File: a\n+++ h\n--- h\n@@ -1 +1 @@\n*** End Patch\n+later",
            Some((2, 1)),
        ),
        (
            "+orphan\n*** Delete File: \n*** Move to: x\n*** Move to: y\n+🐙\r\n-終",
            Some((1, 1)),
        ),
        (
            "*** Move to: ignored\n*** Add File: \n+\0\n-\r\n*** End of File\n+after\n",
            Some((2, 1)),
        ),
        (
            "*** Update File: x\n\u{2028}+not a line\n--\n+one\n+two\n",
            Some((2, 1)),
        ),
        (
            "*** Add File: \n*** End Patch\n*** Begin Patch\n*** End Patch\n-",
            Some((0, 1)),
        ),
    ] {
        check_counts(patch, expected);
    }
    let wide = "🦀".repeat(65_536);
    check_counts(&format!("*** Add File: x\n+{wide}\n-{wide}"), Some((1, 1)));
}

#[test]
fn ab_live_helpers() {
    let mut exercised = 0;
    for value in [
        json!(null),
        json!(0),
        json!(false),
        json!({"x":7}),
        json!([]),
        json!(["α", "β"]),
        json!(["", ""]),
        json!([null, " ", 2]),
        json!([false, "ok", 2]),
        json!(""),
        json!("\t\r\n  "),
        json!("a\nb"),
        json!("α".repeat(120)),
        json!("я".repeat(121)),
        json!("🦀".repeat(161)),
        json!("*** Add File: a\n+1"),
        json!("*** Move to: z\n-old"),
    ] {
        for args in [
            json!({"cmd":value,"code":value,"paths":value,"query":value,"patch":value,
                "input":"*** Delete File: z\n-0","max_output_tokens":5,"z":9,"a":1,
                "plan":[{"step":value,"status":"in_progress"}, {"step":"x","status":"new"}]}),
            json!({"body":value,"path":value,"justification":value,"file_path":value,
                "input":value,"yield_time_ms": 12,"command":value, "zzz":42}),
        ] {
            for name in [
                "exec_command",
                "read_file",
                "read_many_files",
                "write_stdin",
                "shell",
                "code_mode",
                "apply_patch",
                "update_plan",
                "git_status",
                "git_log",
                "web_search",
                "request_permissions",
                "lsp_hover",
                "probe",
                "",
                "view_image",
                "find_files",
                "grep",
            ] {
                let key = before::subject_key(name, &args);
                assert_eq!(after::subject_key(name, &args), key);
                assert_eq!(before::display_name(name), after::display_name(name));
                assert_eq!(before::patch_text(&args), after::patch_text(&args));
                assert_eq!(
                    before::path_list_preview(name, &args),
                    after::path_list_preview(name, &args)
                );
                assert_eq!(
                    format!("{:?}", before::plan_steps(&args).collect::<Vec<_>>()),
                    format!("{:?}", after::plan_steps(&args).collect::<Vec<_>>())
                );
                for key in [key, None] {
                    assert_eq!(
                        format!("{:?}", before::other_args(&args, key).collect::<Vec<_>>()),
                        format!("{:?}", after::other_args(&args, key).collect::<Vec<_>>())
                    );
                }
                assert_eq!(
                    before::patch_text(&args).and_then(before::patch_line_stats),
                    after::patch_text(&args).and_then(after::patch_line_stats)
                );
                exercised += 1;
            }
        }
    }
    assert_eq!(exercised, 612);
}
