
// Append to menu.rs in disposable stock/patched checkouts.
#[cfg(test)]
#[test]
fn emit_menu_matrix() {
    for path in ["", "src/файл.rs", "src/subfolder"] {
        for flags in 0..16 {
            let menu = build(&Target {
                path,
                directory: flags & 1 != 0,
                absolute: "/fixture/абсолютный путь",
                repository: flags & 2 != 0,
                changed: flags & 4 != 0,
                restorable: flags & 8 != 0,
            });
            println!("menu-matrix {}", serde_json::to_string(&menu).unwrap());
        }
    }
}
