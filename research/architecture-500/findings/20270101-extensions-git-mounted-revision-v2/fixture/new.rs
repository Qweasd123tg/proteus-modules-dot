use std::sync::{Arc,Weak};
use crate::{Value,ValueExt,json,PanelSelection,Projection,SharedTabbedTree};
use crate::model::{self,CollapsedSections,Counts,FileRow,Group,Staging};
use crate::widgets::{file_status,stage_action};
use crate::ui::{Node,stats,tree};
pub(super) struct MountedChanges {
    snapshot: Weak<Value>,
    group: Group,
    collapsed: CollapsedSections,
    counts: Counts,
    rows: Weak<Vec<Value>>,
    path_starts: Box<[Option<usize>]>,
}

fn selected_rows(
    rows: &[Value],
    path_starts: &[Option<usize>],
    selected: Option<&str>,
) -> Vec<usize> {
    let Some(selected) = selected else {
        return Vec::new();
    };
    let logical = FileRow::parse(selected).1;
    let mut first = None;
    let mut exact = Vec::new();
    for (i, (row, start)) in rows.iter().zip(path_starts).enumerate() {
        let Some(start) = start else { continue }; // Section headers have no path.
        let id = row.str("id");
        if id == selected {
            exact.push(i);
        } else if first.is_none()
            && id
                .get(*start..)
                .is_some_and(|path| path == logical || path == selected)
        {
            first = Some(i);
        }
    }
    if exact.is_empty() {
        exact.extend(first);
    }
    exact
}

fn change_tree(rows: Vec<Value>) -> Value {
    tree("changes", rows, "tree")
        .with("chevrons", false)
        .with("indent", 16)
}

/// Zed's entry context menu.
fn entry_menu((path, file): (&str, &str), status: &str, staging: Staging, created: bool) -> Value {
    // Each row owns seven actions. Allocate their final field count up front
    // instead of growing them and compacting the entire nested menu afterwards.
    fn action<const FIELDS: usize>(label: &str, name: &str) -> Value {
        let mut fields = serde_json::Map::with_capacity(FIELDS);
        fields.insert("label".into(), label.into());
        fields.insert("action".into(), name.into());
        Value::Object(fields)
    }

    let (label, undo, title) = if created {
        ("Удалить файл", "trash", format!("Удалить `{file}`?"))
    } else if status == "deleted" {
        (
            "Восстановить файл",
            "discard",
            format!("Восстановить `{file}`?"),
        )
    } else {
        (
            "Discard Changes",
            "discard",
            format!("Отменить изменения в `{file}`?"),
        )
    };
    let ask = Value::Object(serde_json::Map::from_iter([
        ("title".into(), title.into_boxed_str().into_string().into()),
        ("message".into(), "Это нельзя отменить.".into()),
        ("ok".into(), label.into()),
        ("danger".into(), true.into()),
    ]));
    Value::Array(vec![
        stage_action(action::<4>, path, staging),
        action::<6>(label, undo)
            .with("value", json!([path]))
            .with("icon", "undo-2")
            .with("danger", true)
            .with("confirm", ask),
        action::<5>("Копировать путь", "copy_path")
            .with("value", path)
            .with("icon", "copy")
            .with("separated", true),
        action::<3>("Копировать относительный путь", "copy").with("value", path),
        action::<5>("Add to .gitignore", "ignore")
            .with("value", json!([path]))
            .with("disabled", !created)
            .with("separated", true),
        action::<4>("Add to .git/info/exclude", "exclude")
            .with("value", json!([path]))
            .with("disabled", !created),
        action::<5>("Открыть diff", "diff")
            .with("value", path)
            .with("icon", "file-diff")
            .with("separated", true),
    ])
}

/// Header and file rows of the changes tree.
pub fn change_rows(
    entries: &[Value],
    group: Group,
    collapsed: &CollapsedSections,
    selected: Option<&str>,
) -> (Vec<Value>, Counts) {
    project_change_rows(entries, group, collapsed, selected, |_| {})
}

fn project_change_rows(
    entries: &[Value],
    group: Group,
    collapsed: &CollapsedSections,
    selected: Option<&str>,
    mut record_path_start: impl FnMut(Option<usize>),
) -> (Vec<Value>, Counts) {
    fn checked(staging: Staging) -> Value {
        match staging {
            Staging::Staged => true.into(),
            Staging::Partial => "mixed".into(),
            Staging::Unstaged => false.into(),
        }
    }

    let (counts, sections) =
        model::panel_sections(entries, group, |section| !collapsed[section.index()]);
    // These three buckets already know the exact visible row count,
    // including collapsed headers and staged/unstaged duplicates.
    let visible = sections
        .iter()
        .map(|bucket| usize::from(bucket.count != 0) + bucket.items.len())
        .sum();
    let mut rows = Vec::with_capacity(visible);
    let selected_path = selected.map(|id| FileRow::parse(id).1);
    let mut exact_selection = false;
    let mut first_match = None;
    for bucket in sections.into_iter().filter(|bucket| bucket.count != 0) {
        let (key, title) = bucket.section.heading();
        record_path_start(None);
        rows.push(
            proteus_extension::ui::tree_header(&format!("section:{key}"), title, bucket.open)
                .with("depth", 0)
                .with("count", bucket.count)
                .with("checked", checked(bucket.checked)),
        );
        let row = FileRow::in_section(bucket.section);
        for entry in bucket.items {
            let path = entry.str("path");
            let status = entry.str("status");
            let display = file_status(status);
            let id = row.id(path);
            // FileRow::id prepends only the presentation prefix.
            record_path_start(Some(id.len() - path.len()));
            let staging = model::staging(entry);
            let (parent, file) = path.rsplit_once('/').unwrap_or(("", path));
            let detail = match entry.opt_str("original").filter(|o| !o.is_empty()) {
                Some(original) => format!("{parent} ← {}", model::name(original))
                    .trim()
                    .to_owned(),
                None => parent.to_owned(),
            };
            let hint = format!("{path} — {}", display.label);
            let is_selected = selected == Some(id.as_str());
            exact_selection |= is_selected;
            if first_match.is_none() && (selected_path == Some(path) || selected == Some(path)) {
                first_match = Some(rows.len());
            }
            // Move owned projections and the menu directly into their wire slots.
            // Tighten formatted strings as the previous JSON conversion did.
            let fields = [
                ("id", id.into_boxed_str().into_string().into()),
                ("label", file.into()),
                ("detail", detail.into()),
                ("depth", 1.into()),
                ("expanded", Value::Null),
                ("icon", display.icon.into()),
                ("icon_tone", display.tone.into()),
                ("selected", is_selected.into()),
                ("checked", checked(row.staging(|| staging))),
                ("strike", display.strike.into()),
                (
                    "menu",
                    entry_menu((path, file), status, staging, model::untracked(entry)),
                ),
                ("hint", hint.into_boxed_str().into_string().into()),
            ];
            let counts =
                model::line_counts(entry).map(|(added, deleted)| ("stats", stats(added, deleted)));
            rows.push(Value::from_iter(fields.into_iter().chain(counts)));
        }
    }
    // Regrouping or staging can retire one presentation ID while leaving
    // the same logical file visible. Preserve the exact half while it still
    // exists; otherwise select one replacement rather than both split rows.
    if !exact_selection && let Some(index) = first_match {
        rows[index]["selected"] = Value::Bool(true);
    }
    (rows, counts)
}

// Core's per-path revision is a diff-cache invalidation token. It is not
// an input to project_change_rows, Counts or the path/selection projection.
// Keep the original exact comparison for ordinary menus and unknown layouts.
fn same_mounted_change_rows(old: &[Value], next: &[Value]) -> bool {
    const WIDE: usize = 128;
    if old.len() < WIDE {
        return old == next;
    }
    old.len() == next.len()
        && old.iter().zip(next).all(|(a, b)| {
            a == b || same_change_except_revision(a, b)
        })
}

// Only the current ordered Core Change record can take this additional
// reuse path. Extra/missing/reordered keys and legacy/malformed values
// remain on the exact-equality path. No token is stored in the row owner.
fn same_change_except_revision(a: &Value, b: &Value) -> bool {
    const FIELDS: [&str; 8] = [
        "path", "original", "status", "staged", "unstaged", "added", "deleted", "revision",
    ];
    fn tracked_status(value: &Value) -> bool {
        matches!(
            value.as_str(),
            Some("modified" | "added" | "deleted" | "renamed" | "conflict")
        )
    }
    fn status(value: &Value) -> bool {
        tracked_status(value) || value.as_str() == Some("untracked")
    }
    fn revision(value: &Value) -> bool {
        value.is_null()
            || value.as_str().is_some_and(|token| {
                token.len() == 16
                    && token.bytes().all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
            })
    }
    let (Some(a), Some(b)) = (a.as_object(), b.as_object()) else {
        return false;
    };
    if a.len() != FIELDS.len() || b.len() != FIELDS.len() {
        return false;
    }
    for (((left_key, left), (right_key, right)), key) in a.iter().zip(b).zip(FIELDS) {
        if left_key != key || right_key != key {
            return false;
        }
        if key == "revision" {
            if !revision(left) || !revision(right) {
                return false;
            }
        } else if left != right
            || !match key {
                "path" => left.as_str().is_some_and(|text| !text.is_empty()),
                "original" => left.is_null() || left.is_string(),
                "status" => status(left),
                // Porcelain-v2 tracked states never emit Untracked in the
                // index column; its '?' record is unstaged only.
                "staged" => left.is_null() || tracked_status(left),
                "unstaged" => left.is_null() || status(left),
                "added" | "deleted" => left.is_null() || left.as_u64().is_some(),
                _ => false,
            }
        {
            return false;
        }
    }
    true
}


struct Git {
 changes: Arc<Value>,
 mounted_changes: Option<MountedChanges>,
 group: Group,
 collapsed: CollapsedSections,
}
impl Git {
    pub(super) fn retain_matching_change_rows(&mut self, next: &Arc<Value>) {
        let Some(mounted) = &mut self.mounted_changes else {
            return;
        };
        if mounted.snapshot.as_ptr() != Arc::as_ptr(&self.changes)
            || mounted.rows.strong_count() == 0
            || mounted.group != self.group
            || mounted.collapsed != self.collapsed
            || !next.bool("repository")
        {
            return;
        }
        let old = self.changes.list("entries");
        // Do not compare a large hidden inventory to save a few header rows.
        if mounted.path_starts.len() < old.len() / 2 {
            return;
        }
        // Rows read only the presentation of these ordered entries. The
        // full new snapshot (including fresh per-path revisions) is still
        // installed by update; only existing mounted roots own these rows.
        if same_mounted_change_rows(old, next.list("entries")) {
            mounted.snapshot = Arc::downgrade(next);
        }
    }

    fn finish_update(&mut self, changes: Arc<Value>) {
        self.retain_matching_change_rows(&changes);
        self.changes = changes;
    }

    fn project(&mut self, selection: Option<&PanelSelection>) -> Projection {
        let changes = Arc::clone(&self.changes);
        let entries = changes.list("entries");
            let group = self.group;
            let collapsed = self.collapsed;
            let (rows, counts) = self
                .mounted_changes
                .as_ref()
                .filter(|saved| {
                    saved.snapshot.as_ptr() == Arc::as_ptr(&changes)
                        && saved.group == group
                        && saved.collapsed == collapsed
                })
                .and_then(|saved| Some((saved.rows.upgrade()?, saved.counts)))
                .unwrap_or_else(|| {
                    let mut path_starts = Vec::new();
                    let (rows, counts) =
                        project_change_rows(entries, group, &collapsed, None, |start| {
                            path_starts.push(start)
                        });
                    let rows = Arc::new(rows);
                    self.mounted_changes = Some(MountedChanges {
                        snapshot: Arc::downgrade(&changes),
                        group,
                        collapsed,
                        counts,
                        rows: Arc::downgrade(&rows),
                        path_starts: path_starts.into_boxed_slice(),
                    });
                    (rows, counts)
                });
            let paths = &self
                .mounted_changes
                .as_ref()
                .expect("rows were projected")
                .path_starts;
            let selected = selected_rows(
                &rows,
                paths,
                selection.and_then(|panel| panel.row.as_deref()),
            );

        Projection { rows, selected, counts }
    }
}
pub struct State { git: Git, root: Projection }
impl State {
 pub fn new(changes: Arc<Value>,group:Group,collapsed:CollapsedSections,selection:Option<&PanelSelection>)->Self{
  let mut git=Git{changes,mounted_changes:None,group,collapsed};
  let root=git.project(selection);
  Self{git,root}
 }
 pub fn step(&mut self,changes:Arc<Value>,selection:Option<&PanelSelection>)->(bool,usize){
  self.git.finish_update(changes);
  let next=self.git.project(selection);
  let rebuilt=!Arc::ptr_eq(&self.root.rows,&next.rows);
  let slots=next.rows.len();
  // Retain the previous mounted row owner through complete projection.
  // No full Host envelope, transport, or controller timing is represented.
  self.root=next;
  (rebuilt,slots)
 }
 pub fn frame(&self)->SharedTabbedTree{
  let Value::Object(tree)=change_tree(Vec::new()) else{unreachable!()};
  SharedTabbedTree{
   label:"Changes",count:Some(self.root.counts.total),second:false,
   primary:vec![Value::Null],secondary:json!({"label":"History","children":[]}),
   tree_index:0,tree,rows:Arc::clone(&self.root.rows),selected:self.root.selected.clone(),
  }
 }
 pub fn counts(&self)->[usize;5]{let c=self.root.counts;[c.total,c.staged,c.tracked,c.untracked,usize::from(c.has_unstaged)]}
 pub fn suggestion(&self)->Option<String>{self.root.counts.suggestion(self.git.changes.list("entries"))}
 pub fn snapshot(&self)->&Arc<Value>{&self.git.changes}
}
