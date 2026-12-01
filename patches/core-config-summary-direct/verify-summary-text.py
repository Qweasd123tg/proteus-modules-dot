"""Compile both source renderers with minimal fixture types and compare bytes."""
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
import sys


def renderer(root):
    source = (root / "crates/proteus-core/src/app_server/config_summary.rs").read_text()
    start = source.index("fn render_config_summary(")
    end = source.index("\n}", start) + 2
    return "pub(super) " + source[start:end]


body = r'''
use std::{path::Path, os::unix::ffi::OsStrExt};
use std::ffi::OsStr;

#[derive(Clone, Copy, Debug)]
enum PermissionMode { Plan, Normal }
struct Profile { name: String }
struct Model { provider: String, model: String }
struct Label(&'static str);
impl Label { fn as_str(&self) -> &str { self.0 } }
struct AgentControl { surface: Label }
struct Tools { enabled: Vec<String> }
struct AppConfig {
    profile: Profile,
    model: Option<Model>,
    modules: Vec<(Label, &'static str)>,
    tools: Tools,
    agent_control: AgentControl,
}
impl AppConfig { fn active_model_config(&self) -> Result<&Model, ()> { self.model.as_ref().ok_or(()) } }
struct ConfigTool { name: String, source: String, safety: String, description: String }
mod core {
    #[derive(Clone, Copy)]
    pub struct ModuleEpoch(pub u64);
    impl ModuleEpoch { pub fn as_u64(self) -> u64 { self.0 } }
}
mod before { use super::*; __BEFORE__ }
mod after { use super::*; use std::fmt::Write; __AFTER__ }

fn main() {
    let mut count = 0;
    for mask in 0..64 {
        let bit = |n: u8| mask & (1 << n) != 0;
        let config = AppConfig {
            profile: Profile { name: "Профиль".into() },
            model: bit(0).then(|| Model { provider: "p".into(), model: "モ".into() }),
            modules: if bit(1) { vec![(Label("context"),"контекст"),(Label("model"),"m")] } else { vec![] },
            tools: Tools { enabled: if bit(2) { vec!["tool X".into(),"тест".into()] } else { vec![] } },
            agent_control: AgentControl { surface: Label("foreground") },
        };
        let files = if bit(3) { vec!["base".into(),"выбор".into()] } else { vec![] };
        let tools: Vec<_> = if bit(4) {
            (0..2048).map(|i| ConfigTool { name: format!("tool {i}"), source: "local".into(),
                      safety: "ReadOnly".into(), description: "description\nстрока".into() }).collect()
        } else { vec![] };
        let mode = if bit(5) { PermissionMode::Plan } else { PermissionMode::Normal };
        for path in [None, Some(Path::new("base.toml")), Some(Path::new(OsStr::from_bytes(b"/tmp/p\xff")))] {
            assert_eq!(before::render_config_summary(&config, path, &files, Path::new("/tmp"), mode, &tools, core::ModuleEpoch(6)),
                       after::render_config_summary(&config, path, &files, Path::new("/tmp"), mode, &tools, core::ModuleEpoch(6)));
            count += 1;
        }
    }
    println!("{count} identical summary texts (including 2048 registered tools and non-UTF8 paths)");
}
'''
before, after = map(Path, sys.argv[1:])
source = body.replace("__BEFORE__", renderer(before)).replace("__AFTER__", renderer(after))
with TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    rust = tmp / "summary.rs"
    binary = tmp / "check"
    rust.write_text(source)
    run(["rustc", "--edition=2024", str(rust), "-o", str(binary)], check=True)
    run([str(binary)], check=True)
