
#[test]
fn arch83_project_docs_projection() -> anyhow::Result<()> {
    use std::fs;
    let temp = tempfile::tempdir()?;
    let root = temp.path().join("root");
    let middle = root.join("mid");
    let cwd = middle.join("leaf");
    fs::create_dir_all(&cwd)?;
    let elsewhere = temp.path().join("outside");
    fs::create_dir_all(&elsewhere)?;
    fs::write(elsewhere.join("AGENTS.md"), "OUTSIDE")?;

    let fixtures: &[(&[u8], &[u8])] = &[
        (b"", b"root fallback"),
        (b"   ", "Ж🦀尾".as_bytes()),
        (b"alpha beta", b"unused"),
        (b"\xff\xfa", b"valid before invalid"),
        ("Ж🦀\t\n".as_bytes(), b"fallback"),
        (b"\0\n", b"non-empty fallback"),
    ];
    let mut ways = 0;
    for (ri, &(root_override, root_regular)) in fixtures.iter().enumerate() {
        fs::write(root.join("AGENTS.override.md"), root_override)?;
        fs::write(root.join("AGENTS.md"), root_regular)?;
        for (mi, &(mid_override, mid_regular)) in fixtures.iter().enumerate() {
            fs::write(middle.join("AGENTS.override.md"), mid_override)?;
            fs::write(middle.join("AGENTS.md"), mid_regular)?;
            fs::write(cwd.join("AGENTS.md"), "last 🦀")?;
            let link = cwd.join("outside.md");
            #[cfg(unix)]
            if !link.symlink_metadata().is_ok() {
                std::os::unix::fs::symlink(elsewhere.join("AGENTS.md"), &link)?;
            }
            for (config_name, files) in [
                ("default", vec!["AGENTS.override.md", "AGENTS.md"]),
                ("escapes", vec!["../../../outside/AGENTS.md", "outside.md", "./AGENTS.md"]),
                ("absent", vec!["NO_FILE", "nested/no_file", "AGENTS.override.md"]),
                ("empty", vec![]),
            ] {
                for amount in [0, 1, 2, 3, 5, 7, 12, 31, 64, 8193] {
                    let files: Vec<_> = files.iter().map(|x| x.to_string()).collect();
                    let repo = RepoAwareContextConfig { project_instruction_files: files.clone(), max_bytes_per_file: amount, ..Default::default() };
                    let codex = CodexContextConfig { project_instruction_files: files, project_doc_max_bytes: amount, ..Default::default() };
                    let a = project_instruction_chunks_from_root(&cwd, &root, &repo)?;
                    let b = codex::codex_project_instruction_chunks(&cwd, &codex, |_| Ok(root.clone()))?;
                    let line = serde_json::to_string(&(a,b))?;
                    let line = line.replace(&root.display().to_string(), "<ROOT>");
                    assert!(!line.contains("OUTSIDE"));
                    eprintln!("ARCH83|{ri}|{mi}|{config_name}|{amount}|{line}");
                    ways += 1;
                }
            }
        }
    }
    assert_eq!(ways,1440);
    Ok(())
}
