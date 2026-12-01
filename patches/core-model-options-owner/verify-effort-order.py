"""Compare exact old/new effort selectors on the same synthetic input space."""
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
import sys


base, candidate = map(Path, sys.argv[1:])
path = "crates/proteus-core/src/app_server"
raw = (base / path / "config_summary.rs").read_text()
old = raw[raw.index("pub(super) fn configured_reasoning_effort_options"):raw.index("impl super::AppServerHandle")]
raw = (candidate / path / "model_selection.rs").read_text()
new = raw[raw.index("fn configured_reasoning_effort_options"):raw.index("fn configured_selection(")]
new = new.replace("fn configured_reasoning_effort_options", "pub(super) fn configured_reasoning_effort_options", 1)
source = r'''
use std::collections::BTreeMap;
mod domain {
    pub struct ModelRef { pub provider: String, pub model: String }
    pub struct ReasoningConfig { pub effort: Option<String> }
}
mod core {
    use super::{BTreeMap, domain::ReasoningConfig};
    pub struct AppConfig {
        pub active_provider: Option<String>,
        pub providers: BTreeMap<String, ProviderProfileConfig>,
    }
    pub struct ProviderProfileConfig {
        pub provider: String,
        pub model: String,
        pub reasoning_efforts: Vec<String>,
        pub reasoning: ReasoningConfig,
    }
}
mod old { use super::core::AppConfig; __OLD__ }
mod new { use super::{core::AppConfig, domain::*}; __NEW__ }
use core::*;
use domain::*;

fn profile(index: usize, model: &str, provider: &str, extras: &[&str]) -> ProviderProfileConfig {
    let mut reasoning_efforts = vec![" ".into(), " shared ".into(), format!("entry-{index}")];
    reasoning_efforts.extend(extras.iter().map(|s| (*s).into()));
    ProviderProfileConfig {
        provider: provider.into(),
        model: model.into(),
        reasoning_efforts,
        reasoning: ReasoningConfig { effort: Some(format!(" default-{index} ")) },
    }
}

fn main() {
    let mut count = 0;
    for active in [None, Some("a"), Some("b"), Some("c"), Some("missing")] {
        for mask in 0..8 {
            for extra in [None, Some(" runtime "), Some(" shared "), Some(" "), Some("entry-1")] {
                for provider in ["p", "q"] {
                    for model in ["one", "two"] {
                        let mut providers = BTreeMap::new();
                        for (i, key) in ["a", "b", "c"].iter().enumerate() {
                            if mask & (1 << i) != 0 {
                                providers.insert((*key).into(), profile(i, if i == 2 {"two"} else {"one"},
                                    if i == 1 {"q"} else {"p"}, &[" shared", " x ", "x"]));
                            }
                        }
                        let config = AppConfig { active_provider: active.map(str::to_owned), providers };
                        let model = ModelRef { provider: provider.into(), model: model.into() };
                        let reasoning = ReasoningConfig { effort: extra.map(str::to_owned) };
                        assert_eq!(old::configured_reasoning_effort_options(&config, &model, &reasoning),
                                   new::configured_reasoning_effort_options(&config, &model, &reasoning));
                        count += 1;
                    }
                }
            }
        }
    }
    println!("{count} identical ordered fallback effort lists");
}
'''.replace("__OLD__", old).replace("__NEW__", new)
with TemporaryDirectory() as d:
    root = Path(d)
    (root / "main.rs").write_text(source)
    run(["rustc", "--edition=2024", str(root/"main.rs"), "-o", str(root/"verify")], check=True)
    run([str(root / "verify")], check=True)
