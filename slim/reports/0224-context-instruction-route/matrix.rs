//! Standalone Linux fixture for the two stock project-instruction entrypoints.
//! Uses a new disposable, local, empty Git repository, never the caller's tree.
use super::*;
use proteus_contracts::{
    contracts::ExecutionAttribution,
    domain::new_execution_id,
    process_module::{ContextBuilderModuleHost, ProcessModuleResult},
};
use std::{fs, io, os::unix::fs::PermissionsExt as _, process::Command};

const ABSENT: &[u8] = b"[missing]";
const DENIED: &[u8] = b"[not readable]";
const DIRS: [&str; 3] = ["", "nested", "nested/deep"];
const FILES: [&str; 2] = ["AGENTS.override.md", "AGENTS.md"];
const LIMITS: [usize; 16] = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 16, 32, 63];
const CASES: [[&[u8]; 6]; 10] = [
    [b"root\n", b"unused", b"aa", b"unused", b"zz", b"end"],
    [b" \r\n", b"ok", b"", b"nested", ABSENT, b"last"],
    [ABSENT, ABSENT, ABSENT, ABSENT, ABSENT, ABSENT],
    [
        "🦀Z".as_bytes(),
        b"base",
        "Шаг".as_bytes(),
        b"bb",
        b"q",
        b"r",
    ],
    [b"x\xf0\x9f", b"fallback", b"zz", b"yy", b"tail", b"unused"],
    [b"\xfftext", b"root", b"q\xffmore", b"yy", b"end", ABSENT],
    [DENIED, b"root", b"nested", b"nn", b"x", b"y"],
    [b"ok", DENIED, DENIED, b"nn", b"x", b"y"],
    [b"r", DENIED, b"s", DENIED, b"t", DENIED],
    [
        " \u{2003}\n".as_bytes(),
        b"ok\n",
        b"\t",
        b"  ",
        b"X\r\n",
        b"Y",
    ],
];
struct Host;
impl ContextBuilderModuleHost for Host {
    fn context_provider_json(&self, _: String, _: String) -> ProcessModuleResult<String> {
        panic!("instructions should never trigger an external provider")
    }
}
fn install(root: &Path, entries: &[&[u8]; 6]) {
    for (i, item) in entries.iter().copied().enumerate() {
        let path = root.join(DIRS[i / 2]).join(FILES[i % 2]);
        if path.exists() {
            fs::remove_file(&path).unwrap();
        }
        if item == ABSENT {
            continue;
        }
        fs::write(&path, item).unwrap();
        if item == DENIED {
            fs::set_permissions(&path, fs::Permissions::from_mode(0)).unwrap();
            assert_eq!(
                fs::File::open(&path).unwrap_err().kind(),
                io::ErrorKind::PermissionDenied
            );
        }
    }
}
fn config(codex: bool, limit: usize, order: &[usize], copies: usize, budget: usize) -> Value {
    let mut cfg = json!({
        "providers":vec!["project_instructions"; copies],
        "project_instruction_files":order.iter().map(|i| FILES[*i]).collect::<Vec<_>>(),
        "max_context_bytes":budget,
        "max_bytes_per_file":if codex {0} else {limit}
    });
    if codex {
        cfg["project_doc_max_bytes"] = json!(limit);
    }
    cfg
}
fn invoke(cwd: &Path, codex: bool, cfg: Value) -> Result<String, String> {
    let module: &dyn ContextBuilderModule = if codex {
        &CodexContextBuilderModule
    } else {
        &RepoAwareContextBuilderModule
    };
    let doc = json!({
        "task": AgentTask::new("task", cwd.to_path_buf()),
        "attribution":ExecutionAttribution::detached(new_execution_id()),
        "config":cfg,
    });
    module
        .build_json(doc.to_string(), &mut Host)
        .map_err(|e| e.message)
}
// Independent expectations use the fixture byte arrays, never a production
// reader, ancestor resolver, classifier, budget function or rendering helper.
fn expected(
    root: &Path,
    entries: &[&[u8]; 6],
    codex: bool,
    limit: usize,
    order: &[usize],
    copies: usize,
    budget: usize,
) -> Result<String, String> {
    let profile = if codex { "codex_context" } else { "repo_aware" };
    let mut chunks = Vec::new();
    let mut cost = 0;
    for _ in 0..copies {
        let mut used = 0;
        for (level, dir) in DIRS.into_iter().enumerate() {
            if codex && used == limit {
                break;
            }
            for &priority in order {
                let data = entries[2 * level + priority];
                if data == ABSENT {
                    continue;
                }
                if data == DENIED {
                    return Err(io::Error::from_raw_os_error(13).to_string());
                }
                let raw = &data[..data.len().min(if codex { limit - used } else { limit })];
                let text = if codex {
                    let last = std::str::from_utf8(raw)
                        .err()
                        .map_or(raw.len(), |e| e.valid_up_to());
                    std::str::from_utf8(&raw[..last]).unwrap().to_owned()
                } else {
                    String::from_utf8_lossy(raw).into_owned()
                };
                if text.trim().is_empty() {
                    continue;
                }
                let mut meta =
                    json!({"provider":"project_instructions", "reason":"project instruction file"});
                let content = if codex {
                    used += raw.len();
                    meta["context_profile"] = json!(profile);
                    let display = if dir.is_empty() {
                        root.to_path_buf()
                    } else {
                        root.join(dir)
                    };
                    format!(
                        "# AGENTS.md instructions for {}\n\n<INSTRUCTIONS>\n{}\n</INSTRUCTIONS>",
                        display.display(),
                        text.trim_end()
                    )
                } else {
                    text
                };
                cost += content.len();
                let mut chunk =
                    ContextChunk::new(format!("{profile}:project_instructions"), content)
                        .with_path(Path::new(dir).join(FILES[priority]))
                        .with_metadata(meta)
                        .with_score(0.95);
                if codex {
                    chunk.render_mode = ContextRenderMode::Verbatim;
                }
                chunks.push(chunk);
                break;
            }
        }
    }
    // The project budget is checked only after all providers complete.
    if cost > budget {
        let mut total = 0;
        for c in &chunks {
            total += c.content.len();
            if total > budget {
                return Err(format!(
                    "max_context_bytes ({budget}) cannot fit loaded project instructions ({total} bytes)"
                ));
            }
        }
        unreachable!();
    }
    if !codex && cost + 4 <= budget {
        chunks.insert(
            0,
            ContextChunk::new("repo_aware:task", "task")
                .with_score(1.0)
                .with_metadata(json!({"provider":"task","reason":"current user task"})),
        );
    }
    let tokens = chunks.iter().map(|c| c.content.len() as u32 / 4 + 1).sum();
    let summary = format!(
        "{profile} context: {copies} configured source entries, {} retained chunks",
        chunks.len()
    );
    Ok(serde_json::to_string(
        &ContextBundle::new(chunks)
            .with_summary(summary)
            .with_token_estimate(tokens),
    )
    .unwrap())
}
#[test]
fn independent_tree_oracle() {
    let tmp = tempfile::tempdir().unwrap();
    let root = tmp.path().canonicalize().unwrap();
    assert!(
        Command::new("git")
            .args(["init", "--quiet", "--template="])
            .current_dir(&root)
            .status()
            .unwrap()
            .success()
    );
    let cwd = root.join(DIRS[2]);
    fs::create_dir_all(&cwd).unwrap();
    for codex in [false, true] {
        let profile = if codex { "codex_context" } else { "repo_aware" };
        let mut n = 0;
        for (scenario, entries) in CASES.iter().enumerate() {
            install(&root, entries);
            let mut check = |limit: usize, order: &[usize], copies: usize, budget: usize| {
                let cfg = config(codex, limit, order, copies, budget);
                let actual = invoke(&cwd, codex, cfg.clone());
                let want = expected(&root, entries, codex, limit, order, copies, budget);
                assert_eq!(actual, want, "{profile} {scenario} {cfg}");
                // Replace only the fixture path, AFTER the exact unmodified comparison.
                let normalized =
                    actual.map(|wire| wire.replace(root.to_str().unwrap(), "<PROJECT>"));
                println!(
                    "ARCH61|{profile}|{n}|{}",
                    json!([scenario, cfg, normalized])
                );
                n += 1;
            };
            for limit in LIMITS {
                check(limit, &[0, 1], 1, 65536);
            }
            check(7, &[1, 0], 1, 65536);
            check(9, &[0, 0, 1], 2, 65536);
            check(3, &[], 1, 65536);
            check(6, &[0, 1], 1, 0);
            check(11, &[0, 1], 1, 4);
            check(11, &[0, 1], 1, 112);
        }
        let missing = invoke(
            &root.join("absent"),
            codex,
            config(codex, 0, &[0, 1], 1, 65536),
        );
        assert_eq!(missing, Err(io::Error::from_raw_os_error(2).to_string()));
        println!(
            "ARCH61|{profile}|{n}|{}",
            json!(["missing-cwd", null, missing])
        );
        assert_eq!(n, 220);
    }
}
