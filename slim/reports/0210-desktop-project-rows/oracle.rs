//! Standalone, headless A/B for the project loop, before painting and focus.
//! Generated fragments use the pinned panel, including SessionLayout::add.
//! The synthetic inputs below are not a substitute for the GPUI anchor test.
#![allow(dead_code)]

extern crate self as proteus_tabs;
mod identity;
pub use identity::ChatKey;
mod order;
mod sessions;
use sessions::{Listing, Row, SessionMarks, View};
use std::collections::{HashMap, HashSet};
use std::path::{Path, PathBuf};
use std::rc::Rc;
use std::time::Instant;

include!("keys.rs");
mod conversations {
    use super::*;
    // Never inspected by the listing or populated in this fixture.
    type AppSessionActivity = ();
    include!("summary.rs");
}
use conversations::ConversationSummary;

type SharedString = String;
mod panel_types {
    use super::*;
    include!("look_order.rs");
}
use panel_types::{Look, OrderGroup, branch_key};
include!("items.rs");
include!("layout.rs");
include!("motion_keys.rs");

struct App(u8);
mod motion {
    use super::*;
    pub fn moving_at(key: &str, open: bool, _: Instant, cx: &App) -> bool {
        assert!(open);
        let bit = if key.starts_with("sessions-fold-") {
            8
        } else if key.starts_with("sessions-more-") {
            16
        } else {
            assert!(key.starts_with("session-branch-"));
            32
        };
        cx.0 & bit != 0
    }
}

struct List {
    search: String,
    collapsed: HashSet<PathBuf>,
    search_collapsed: HashSet<PathBuf>,
    expanded: HashSet<PathBuf>,
    branches: HashSet<ChatKey>,
}
include!("open.rs");
struct Cursor;
impl Cursor {
    fn has_more(&self) -> bool {
        true
    }
}
struct Panel {
    session_list: List,
    codex_catalogs: HashMap<PathBuf, Cursor>,
}

mod after;
mod before;

#[test]
fn project_list_trace() {
    let path = Path::new("/synthetic/project");
    let key = |i: usize| ChatKey::Codex(format!("c{i}"));
    let marks = SessionMarks::default();
    let mut cases = 0;
    for n in [0usize, 1, 4, 5, 6, 8, 15] {
        // Two descendants on the last root. Search "leaf" retains ancestors;
        // "match" keeps every row, including otherwise folded projects.
        let summaries: Vec<_> = (0..if n == 0 { 0 } else { n + 2 })
            .map(|i| ConversationSummary {
                key: key(i),
                parent: (i >= n).then(|| key(i - 1)),
                workspace_path: path.into(),
                updated_at_ms: Some(100 - i as u64),
                preview: Some(if i == n + 1 { "match leaf" } else { "match" }.into()),
                message_count: 0,
                proteus_session_id: None,
                activity: None,
            })
            .collect();
        for current in [
            None,
            Some(0),
            Some(4),
            Some(5),
            Some(7),
            Some(n + 1),
            Some(999),
        ] {
            let active = current.map(key);
            for search in ["", "match", "leaf"] {
                let listing = marks.arrange(
                    &summaries,
                    &View {
                        archived: false,
                        search,
                        active: active.as_ref(),
                    },
                );
                for flags in 0..128u8 {
                    let set = |bit| {
                        if flags & bit != 0 {
                            HashSet::from([path.to_path_buf()])
                        } else {
                            HashSet::new()
                        }
                    };
                    let cx = App(flags);
                    let panel = Panel {
                        session_list: List {
                            search: search.to_string(),
                            collapsed: set(1u8),
                            search_collapsed: set(1u8),
                            expanded: set(2u8),
                            branches: if flags & 64 != 0 {
                                summaries.iter().map(|s| s.key.clone()).collect()
                            } else {
                                HashSet::new()
                            },
                        },
                        codex_catalogs: if flags & 4 != 0 {
                            HashMap::from([(path.to_path_buf(), Cursor)])
                        } else {
                            HashMap::new()
                        },
                    };
                    for limit in [0, 1, 3, 20] {
                        let stock = panel.before(&listing, active.as_ref(), limit, &cx);
                        let candidate = panel.after(&listing, active.as_ref(), limit, &cx);
                        assert_eq!(
                            stock, candidate,
                            "n={n} current={current:?} search={search} flags={flags} limit={limit}"
                        );
                        cases += 1;
                    }
                }
            }
        }
    }
    assert_eq!(cases, 75_264);
}
