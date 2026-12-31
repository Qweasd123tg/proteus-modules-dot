//! Decoded Git history pages and records, shared by state and presentation.

use std::borrow::Cow;
use std::rc::Rc;

use proteus_extension::{Value, ValueExt};

use crate::graph;

/// Loaded pages of `/workspace/log`.
#[derive(Debug, Default)]
pub struct Log {
    // Within one Log the entries are append-only. Replacing history replaces
    // the Log and its search projection together.
    pub entries: Vec<LogEntry>,
    pub(super) search_index: Option<GraphSearchIndex>,
    pub more: bool,
    head: Option<String>,
    // An older or incomplete reply cannot prove that its offset still applies.
    unverified_branch_tail: bool,
    graph_rows: Vec<graph::Row>,
}

/// One bounded projection of the loaded graph, not another copy of its data.
#[derive(Debug)]
pub(super) struct GraphSearchIndex {
    pub(super) query: String,
    pub(super) case_sensitive: bool,
    // Rows before this index have already been matched; the log may
    // have appended fresh pages since the last full search.
    pub(super) entry_count: usize,
    // None means even this prefix exceeded the cap; stream dense matches.
    pub(super) rows: Option<Box<[u32]>>,
    pub(super) toolbar: Option<GraphToolbarMemo>,
}

#[derive(Debug)]
pub(super) struct GraphToolbarMemo {
    pub(super) entries: usize,
    pub(super) selected: Option<Box<str>>,
    pub(super) position: (usize, usize),
}

/// The top-level log record has a fixed set of fields used by History and Graph.
#[derive(Debug)]
pub struct LogEntry {
    hash: Box<str>,
    short: ShortHash,
    identity: AuthorIdentity,
    summary: Box<str>,
    pub(super) parents: Parents,
    pub(super) refs: Box<[LogRef]>,
    pub(super) time: Option<f64>,
}

// Git chooses the abbreviation length. Reuse the immutable full hash
// only for an exact prefix, preserving any other label byte for byte.
#[derive(Debug)]
enum ShortHash {
    Prefix(usize),
    Label(Box<str>),
}

/// Graph lanes read string IDs only. The HEAD check also needs to know
/// whether the raw list has any entries (including malformed entries).
#[derive(Debug)]
pub(super) enum Parents {
    Root,
    // Parent presence is sufficient for branch history and malformed graph rows.
    Present,
    Single(Box<str>),
    Merge(Box<[Box<str>]>),
}

impl Parents {
    fn from_values(parents: &[Value], graph: bool) -> Self {
        if parents.is_empty() {
            return Self::Root;
        }
        if !graph {
            return Self::Present;
        }
        let mut ids = parents
            .iter()
            .filter_map(Value::as_str)
            .map(Box::<str>::from);
        let Some(first) = ids.next() else {
            return Self::Present;
        };
        let Some(second) = ids.next() else {
            return Self::Single(first);
        };
        Self::Merge([first, second].into_iter().chain(ids).collect())
    }

    pub(super) fn has_any(&self) -> bool {
        !matches!(self, Self::Root)
    }

    pub(super) fn ids(&self) -> impl Iterator<Item = &str> {
        let names: &[Box<str>] = match self {
            Self::Root | Self::Present => &[],
            Self::Single(name) => std::slice::from_ref(name),
            Self::Merge(names) => names,
        };
        names.iter().map(AsRef::as_ref)
    }
}

#[derive(Debug)]
pub(super) struct LogRef {
    pub(super) name: Box<str>,
    pub(super) kind: RefKind,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(super) enum RefKind {
    Head,
    Branch,
    Tag,
    Other,
}

/// Only GitHub's numbered noreply form provides a public account identifier.
/// Ordinary addresses and legacy names stay local. Never derive an image URL
/// from email text or submit a hash to a lookup service.
pub(super) fn github_id(email: &str) -> Option<std::num::NonZeroU64> {
    let (local, host) = email.split_once('@')?;
    if !host.eq_ignore_ascii_case("users.noreply.github.com") {
        return None;
    }
    let (number, login) = local.split_once('+')?;
    let login = login.strip_suffix("[bot]").unwrap_or(login);
    if number.starts_with('0')
        || !number.bytes().all(|b| b.is_ascii_digit())
        || login.is_empty()
        || login.len() > 39
        || login.starts_with('-')
        || login.ends_with('-')
        || login.contains("--")
        || !login
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || b == b'-')
    {
        return None;
    }
    number.parse().ok()
}

#[derive(Debug)]
struct AuthorIdentity {
    text: AuthorText,
    author_end: usize,
    github_user_id: Option<std::num::NonZeroU64>,
}

#[derive(Debug)]
enum AuthorText { Owned(Box<str>), Shared(Rc<str>) }

impl AuthorText {
    fn as_str(&self)->&str {
        match self { Self::Owned(text)=>text, Self::Shared(text)=>text }
    }
}

impl AuthorIdentity {
    fn new(author: &str, email: &str, graph: bool) -> Self {
        let text = if graph && !email.is_empty() {
            let mut text = String::with_capacity(author.len() + email.len());
            text.push_str(author);
            text.push_str(email);
            text.into_boxed_str()
        } else {
            author.into()
        };
        Self { text: AuthorText::Owned(text), author_end: author.len(), github_user_id: github_id(email) }
    }
    fn share(&mut self) -> Self {
        if let AuthorText::Owned(text)=&mut self.text {
            if text.is_empty() { return Self { text: AuthorText::Owned(Box::<str>::default()), author_end:self.author_end, github_user_id:self.github_user_id }; }
            self.text=AuthorText::Shared(Rc::from(std::mem::take(text)));
        }
        let AuthorText::Shared(text)=&self.text else { unreachable!() };
        Self { text: AuthorText::Shared(Rc::clone(text)), author_end:self.author_end, github_user_id:self.github_user_id }
    }
}

#[derive(Default)]
struct RecentIdentities<'a> {
    recent: [Option<((&'a str,&'a str),usize)>; 2],
}

impl<'a> RecentIdentities<'a> {
    fn read(&mut self, author: &'a str, email: &'a str, entries:&mut [LogEntry]) -> AuthorIdentity {
        let key=(author,email);
        if self.recent[0].is_some_and(|(saved,_)|saved==key) {
            return entries[self.recent[0].unwrap().1].identity.share();
        }
        if self.recent[1].is_some_and(|(saved,_)|saved==key) {
            self.recent.swap(0,1);
            return entries[self.recent[0].unwrap().1].identity.share();
        }
        self.recent=[Some((key,entries.len())), self.recent[0]];
        AuthorIdentity::new(author,email,true)
    }
}
impl LogEntry {
    fn decode_with_identity(entry: &Value, graph: bool, identity:AuthorIdentity) -> Self {
        let hash: Box<str> = entry.str("hash").into();
        let short = match entry.opt_str("short") {
            Some(label) if hash.starts_with(label) => ShortHash::Prefix(label.len()),
            label => ShortHash::Label(label.unwrap_or_default().into()),
        };
        Self {
            hash,
            short,
            identity,
            summary: entry.str("summary").into(),
            parents: Parents::from_values(entry.list("parents"), graph),
            refs: entry
                .list("refs")
                .iter()
                .filter_map(|chip| {
                    let kind = match chip.str("kind") {
                        "tag" => RefKind::Tag,
                        _ if !graph => return None,
                        "head" => RefKind::Head,
                        "branch" => RefKind::Branch,
                        _ => RefKind::Other,
                    };
                    Some(LogRef {
                        name: chip.str("name").into(),
                        kind,
                    })
                })
                .collect(),
            time: entry.f64("time"),
        }
    }
}

#[cfg(test)]
impl From<Value> for LogEntry {
    fn from(entry: Value) -> Self {
        Self::decode_with_identity(&entry, true, AuthorIdentity::new(entry.str("author"),entry.str("email"),true))
    }
}

impl LogEntry {
    pub fn author(&self)->&str { &self.identity.text.as_str()[..self.identity.author_end] }
    pub fn email(&self)->&str { &self.identity.text.as_str()[self.identity.author_end..] }
    pub fn github_user_id(&self)->Option<std::num::NonZeroU64> { self.identity.github_user_id }
    pub fn hash(&self) -> &str {
        &self.hash
    }

    pub fn short(&self) -> &str {
        match &self.short {
            ShortHash::Prefix(end) => &self.hash[..*end],
            ShortHash::Label(label) => label,
        }
    }

    pub fn summary(&self) -> &str {
        summary_or_placeholder(&self.summary)
    }
}

pub(super) fn short_prefix(hash: &str) -> &str {
    let boundary = hash.char_indices().nth(7);
    boundary.map_or(hash, |(end, _)| &hash[..end])
}

fn is_full_oid(oid: &str) -> bool {
    matches!(oid.len(), 40 | 64) && oid.bytes().all(|b| b.is_ascii_hexdigit())
}

pub(super) fn oid_matches(oid: &str, prefix: &str) -> bool {
    is_full_oid(oid)
        && oid
            .get(..prefix.len())
            .is_some_and(|start| start.eq_ignore_ascii_case(prefix))
}

impl Log {
    #[cfg(test)]
    pub(super) fn from_page(page: Value) -> Self {
        Self::decode_page(&page, true)
    }

    // The branch panel preserves pages and offsets when closed, but never
    // draws lanes, searches email, or shows non-tag ref chips. The graph
    // loads its own all-refs pages, including their full identities.
    pub(super) fn decode_page(page: &Value, graph: bool) -> Self {
        let more = page.bool("has_more");
        let head = page
            .opt_str("head")
            .filter(|oid| is_full_oid(oid))
            .map(str::to_owned);
        let rows=page.list("entries");
        let mut entries=Vec::with_capacity(rows.len());
        if graph {
            let mut identities=RecentIdentities::default();
            for entry in rows {
                let identity=identities.read(entry.str("author"),entry.str("email"),&mut entries);
                entries.push(LogEntry::decode_with_identity(entry,true,identity));
            }
        } else {
            entries.extend(rows.iter().map(|entry| LogEntry::decode_with_identity(entry,false,AuthorIdentity::new(entry.str("author"),entry.str("email"),false))));
        }
        Self {
            entries,
            search_index: None,
            more,
            head,
            unverified_branch_tail: false,
            graph_rows: Vec::new(),
        }
    }

    pub(super) fn graph_rows(&mut self) -> (&[LogEntry], Cow<'_, [graph::Row]>) {
        let entries = &self.entries;
        // Rows only append to a Log. A workspace/HEAD replacement owns a
        // different Log, even if the new history has the same size.
        if !self.graph_rows.is_empty() && self.graph_rows.len() == entries.len() {
            return (entries, Cow::Borrowed(&self.graph_rows));
        }
        self.graph_rows = Vec::new();
        let rows = layout(entries);
        // Bound both the row slots and the spill vectors (their largest
        // capacity for eight segments is eight). Keep dense graphs transient.
        if rows.len() <= 1024
            && rows
                .iter()
                .all(|r| r.up().len() <= 8 && r.down().len() <= 8)
        {
            self.graph_rows = rows;
            (entries, Cow::Borrowed(&self.graph_rows))
        } else {
            (entries, Cow::Owned(rows))
        }
    }

    pub(super) fn can_page_branch(&self) -> bool {
        self.more && self.head.is_some() && !self.unverified_branch_tail
    }

    /// False means this offset belongs to another HEAD and the caller must
    /// start a new generation. Only the all-refs view accepts older replies
    /// without a confirmation; branch history keeps its confirmed prefix.
    pub(super) fn append_compatible_page<const ALL: bool>(&mut self, page: Self) -> bool {
        match (self.head.as_deref(), page.head.as_deref()) {
            (Some(current), Some(incoming)) if !current.eq_ignore_ascii_case(incoming) => {
                return false;
            }
            (Some(_), Some(_)) => {}
            _ if !ALL => {
                self.unverified_branch_tail = true;
                return true;
            }
            _ => {}
        }
        self.entries.extend(page.entries);
        self.more = page.more;
        true
    }
}

pub(super) fn layout(entries: &[LogEntry]) -> Vec<graph::Row> {
    let prefix = if entries.len() >= 128 {
        entries.windows(2).take_while(|pair| {
            matches!(&pair[0].parents, Parents::Single(parent) if parent.as_ref() == pair[1].hash())
        }).count()
    } else {
        0
    };
    let start = if prefix >= 128 { prefix } else { 0 };
    graph::layout_with_linear_prefix(
        (start != 0).then(|| (start, entries.len(), entries[start].hash())),
        entries[start..].iter().map(|entry| (entry.hash(), entry.parents.ids())),
    )
}

/// Missing commit metadata is not a timestamp at the Unix epoch.
pub(super) fn commit_time(timestamp: Option<f64>) -> String {
    timestamp.map_or_else(|| "—".to_owned(), proteus_extension::local_time)
}

pub fn summary(entry: &Value) -> &str {
    summary_or_placeholder(entry.str("summary"))
}

fn summary_or_placeholder(summary: &str) -> &str {
    if summary.is_empty() {
        "(без описания)"
    } else {
        summary
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use proteus_extension::json;

    fn page(head: Value, row: &str, more: bool) -> Log {
        Log::from_page(
            json!({"head":head, "entries":[{"hash":row,"summary":row}], "has_more":more}),
        )
    }

    #[test]
    fn linear_prefix_layout_keeps_the_same_rows_when_the_graph_branches() {
        for fork in [None, Some(3), Some(257), Some(510)] {
            let history = Log::from_page(proteus_extension::json!({"entries":
                (0..512).map(|i| {
                    let parents = if fork == Some(i) {
                        vec![format!("n{}", i + 1), format!("n{}", i + 2)]
                    } else if i == 511 {
                        Vec::new()
                    } else {
                        vec![format!("n{}", i + 1)]
                    };
                    proteus_extension::json!({"hash":format!("n{i}"),"parents":parents})
                }).collect::<Vec<_>>()
            }));
            let expected = graph::layout(history.entries.iter().map(|entry| (entry.hash(), entry.parents.ids())));
            assert_eq!(layout(&history.entries), expected);
        }
    }

    #[test]
    fn graph_topology_only_retains_small_sparse_geometry() {
        let mut history = Log::from_page(proteus_extension::json!({"entries":
            (0..1024).map(|i| proteus_extension::json!({
                "hash":format!("n{i}"), "parents":[format!("n{}", i + 1)]
            })).collect::<Vec<_>>()
        }));
        let (_, first) = history.graph_rows();
        assert!(matches!(first, Cow::Borrowed(_)));
        assert_eq!(first.len(), 1024);
        assert_eq!(std::mem::size_of::<graph::Segment>(), 3);
        eprintln!(
            "graph row slots: {} bytes each",
            std::mem::size_of::<graph::Row>()
        );
        history
            .entries
            .push(LogEntry::from(proteus_extension::json!({"hash":"n1024"})));
        let (_, expanded) = history.graph_rows();
        assert!(matches!(expanded, Cow::Owned(_)));
        assert_eq!(expanded.len(), 1025);
        assert!(history.graph_rows.is_empty());

        // Multiple disjoint pending first-parent routes make a dense graph.
        // Geometry is still rendered, but it must not survive between draws.
        let mut dense = Log::from_page(proteus_extension::json!({"entries":
            (0..32).map(|i| proteus_extension::json!({
                "hash":format!("open{i}"), "parents":[format!("offscreen{i}")]
            })).collect::<Vec<_>>()
        }));
        let (_, geometry) = dense.graph_rows();
        assert!(
            geometry
                .iter()
                .any(|r| r.up().len() > 8 || r.down().len() > 8)
        );
        assert!(matches!(geometry, Cow::Owned(_)));
        assert!(dense.graph_rows.is_empty());
    }

    #[test]
    fn branch_keeps_graph_independent_tag_order_and_raw_parent_presence() {
        for (parents, present) in [
            (json!([]), false),
            (json!(false), false),
            (json!([null]), true),
            (json!(["a", "b"]), true),
        ] {
            let row = json!({"hash":"abc","short":"a","author":"author","email":"find-in-graph",
                "summary":"original","time":9,"parents":parents,
                "refs":[{"kind":"head","name":"HEAD"},{"kind":"tag","name":"b"},{"kind":"tag","name":"a"},{"kind":"custom","name":"other"}]});
            let full = LogEntry::decode(&row, true);
            let branch = LogEntry::decode(&row, false);
            assert_eq!(&*full.email, "find-in-graph");
            assert_eq!(full.refs.len(), 4);
            assert_eq!(full.parents.has_any(), present);
            assert!(branch.email.is_empty() && branch.parents.ids().next().is_none());
            assert_eq!(branch.parents.has_any(), present);
            assert_eq!(
                (branch.hash(), branch.short(), &branch.author, branch.time),
                (full.hash(), full.short(), &full.author, full.time)
            );
            assert!(
                branch
                    .refs
                    .iter()
                    .map(|chip| chip.name.as_ref())
                    .eq(["b", "a"])
            );
        }
    }

    #[test]
    fn short_labels_borrow_only_exact_prefixes_in_graph_and_branch() {
        for (label, prefix) in [
            ("abcdef012", true),
            ("ab", true),
            ("abcdef012λ", true),
            ("ABCDEF0", false),
            ("alias", false),
            ("abcdef012λ-extra", false),
        ] {
            let row = json!({"hash":"abcdef012λ", "short":label});
            for entry in [LogEntry::decode(&row, true), LogEntry::decode(&row, false)] {
                assert_eq!(entry.short(), label);
                assert_eq!(entry.hash().as_ptr() == entry.short().as_ptr(), prefix);
            }
        }
    }

    #[test]
    fn branch_pages_share_only_the_same_full_head() {
        let a = json!(format!("1234567{}", "a".repeat(57)));
        let b = json!(format!("1234567{}", "b".repeat(57)));
        let mut log = page(a.clone(), "first", true);
        let first = log.entries[0].summary().as_ptr();
        assert!(log.can_page_branch());
        let same = json!(a.as_str().unwrap().to_ascii_uppercase());
        assert!(log.append_compatible_page::<false>(page(same, "second", true)));
        assert_eq!(log.entries.len(), 2);
        assert_eq!(log.entries[0].summary().as_ptr(), first);
        assert!(log.can_page_branch());
        assert!(
            !log.append_compatible_page::<false>(page(b, "other-branch", false)),
            "same short prefix does not make offsets compatible"
        );
        assert_eq!(log.entries.len(), 2);
    }

    #[test]
    fn unknown_head_keeps_the_confirmed_prefix_without_offering_more() {
        let old = Log::from_page(json!({"entries":[{"hash":"first"}],"has_more":true}));
        assert_eq!(old.entries.len(), 1);
        assert!(old.more);
        assert!(!old.can_page_branch());
        let a = json!("aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa");
        for bad in [Value::Null, json!("1234567"), json!(123)] {
            let mut log = page(a.clone(), "first", true);
            assert!(log.append_compatible_page::<false>(page(bad, "unconfirmed", false)));
            assert_eq!(log.head.as_deref(), a.as_str());
            assert_eq!(log.entries.len(), 1);
            assert!(log.more, "retained prefix is visibly incomplete");
            assert!(!log.can_page_branch());
        }
    }
}
