#[cfg(test)]
#[test]
fn synthetic_row_hints_and_copy_menu_lexical_paths() {
    for cwd in [
        None,
        Some(""),
        Some("///"),
        Some("/workspace/normal/"),
        Some("/workspace/папка/"),
        Some("relative/proj"),
    ] {
        for (path, label, kind, expanded) in [
            ("", "Проект", Kind::Directory, Some(true)),
            ("src", "src", Kind::Directory, Some(false)),
            ("src/папка/雪.rs", "雪.rs", Kind::File, None),
            ("docs/readme.md", "readme.md", Kind::File, None),
            ("a//b", "b", Kind::File, None),
            ("assets/icon.svg", "icon.svg", Kind::Symlink, None),
        ] {
            let line = Line {
                path: path.to_owned(),
                label: label.to_owned(),
                kind,
                expanded,
                depth: 1,
            };
            let row = Files::project_row(line, (None, false, false), true, cwd, Some(path));
            assert!(row["hint"].is_string());
            assert_eq!(row["hint"], row["menu"][2]["value"]);
            assert_eq!(row["menu"][2]["action"], "copy");
            println!("ROW {cwd:?} {path:?} {row}");
        }
    }
}
