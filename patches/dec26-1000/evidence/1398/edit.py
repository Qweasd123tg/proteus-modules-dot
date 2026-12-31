from pathlib import Path
import subprocess
d=Path('/tmp/tui-gallery-projection-v2')
m=(d/'model.rs').read_text();s=(d/'scan.rs').read_text();v=(d/'viewer.rs').read_text()
m=m.replace('/// The hash of an inline file\'s bytes, which a data URI, a [`lazy_uri`]','''// The memo below is thread-local and clears as a unit. A gallery which
// reused its previous projection must observe every clear, including one
// caused by a different tile or the selection itself.
thread_local!(static KEY_EPOCH: std::cell::Cell<u64> = const { std::cell::Cell::new(0) });

pub(super) fn key_epoch() -> Option<u64> {
    let epoch = KEY_EPOCH.get();
    (epoch != u64::MAX).then_some(epoch)
}

/// The hash of an inline file's bytes, which a data URI, a [`lazy_uri`]''',1)
m=m.replace('''        if keys.len() >= 1024 {
            keys.clear();''','''        if keys.len() >= 1024 {
            keys.clear();
            KEY_EPOCH.set(KEY_EPOCH.get().saturating_add(1));''',1)
old='''pub(super) fn selection(mut items: Vec<MediaItem>, item: Option<&MediaItem>) -> (Vec<MediaItem>, Option<usize>) {
    if items.is_empty() {
        return (items, None);
    }
    let mut sources = indexmap::IndexSet::new();
    items.retain(|entry| sources.insert(media_source(entry)));
    let index = selected_index(&sources, item);
    // The viewer can outlive a page with many references to just one file.
    items.shrink_to_fit();
    (items, index)
}'''
new='''pub(super) fn selection(items: Vec<MediaItem>, item: Option<&MediaItem>) -> (Vec<MediaItem>, Option<usize>) {
    let (items, index, _) = select_items::<false>(items, item);
    (items, index)
}

/// Whether the same projection could run again without mutating or seeing
/// different memo entries. Any failed data-URI lookup or clear disqualifies
/// it: another source may later insert the same approximate key.
pub(super) fn selection_certified(
    items: Vec<MediaItem>,
    item: Option<&MediaItem>,
    memo: u64,
) -> (Vec<MediaItem>, Option<usize>, bool) {
    let (items, index, stable) = select_items::<true>(items, item);
    (items, index, stable && key_epoch() == Some(memo))
}

fn select_items<const CERTIFY: bool>(
    mut items: Vec<MediaItem>,
    item: Option<&MediaItem>,
) -> (Vec<MediaItem>, Option<usize>, bool) {
    if items.is_empty() {
        return (items, None, true);
    }
    let mut sources = indexmap::IndexSet::new();
    let mut stable = true;
    let mut source = |entry: &MediaItem| {
        let key = media_source(entry);
        // For a data URI, only the unchanged URI fallback reuses this Arc.
        // File-path precedence and successful memo/hash lookups return a
        // distinct key. A fallback may become a memo hit later.
        if CERTIFY && Arc::ptr_eq(&key, &entry.uri) && entry.uri.starts_with("data:") {
            stable = false;
        }
        key
    };
    items.retain(|entry| sources.insert(source(entry)));
    let index = match item {
        Some(item) => sources.get_index_of(&source(item)),
        None => sources.len().checked_sub(1),
    };
    // The viewer can outlive a page with many references to just one file.
    items.shrink_to_fit();
    (items, index, stable)
}'''
assert old in m;m=m.replace(old,new,1)
s=s.replace('    found: usize,\n}', '    found: usize,\n    memo: u64,\n}',1)
s=s.replace('''        Rc::ptr_eq(&self.scan, &other.scan) && self.revision == other.revision && self.found == other.found
    }
}''','''        Rc::ptr_eq(&self.scan, &other.scan)
            && self.revision == other.revision
            && self.found == other.found
            && self.memo == other.memo
    }

    pub(super) fn memo(&self) -> u64 {
        self.memo
    }
}''',1)
s=s.replace('''    fn stamp(&self, revision: Option<u64>, found: usize) -> Option<ProjectionStamp> {''','''    fn stamp(&self, revision: Option<u64>, found: usize, memo: Option<u64>) -> Option<ProjectionStamp> {''',1)
s=s.replace('Some(ProjectionStamp { scan: self.projection.clone(), revision, found })','Some(ProjectionStamp { scan: self.projection.clone(), revision, found, memo: memo.filter(|epoch| *epoch != u64::MAX)? })',1)
s=s.replace('''let (revision, found) = (tui.data.flushed_revision(), checks::found_count(tui));''','''let (revision, found, memo) = (tui.data.flushed_revision(), checks::found_count(tui), model::key_epoch());''',1)
s=s.replace('let stamp = scan.stamp(revision, found);','let stamp = scan.stamp(revision, found, memo);',1)
for old,new in [('stamp(Some(3), 2)','stamp(Some(3), 2, Some(1))'),('stamp(Some(4), 2)','stamp(Some(4), 2, Some(1))'),('stamp(Some(3), 3)','stamp(Some(3), 3, Some(1))'),('stamp(None, 2)','stamp(None, 2, Some(1))'),('stamp(Some(u64::MAX), 2)','stamp(Some(u64::MAX), 2, Some(1))'),('stamp(Some(3), usize::MAX)','stamp(Some(3), usize::MAX, Some(1))')]:
 s=s.replace(old,new)
s=s.replace('        assert!(scan.stamp(None, 2, Some(1)).is_none());','''        assert!(!stamp.matches(&scan.stamp(Some(3), 2, Some(2)).unwrap()));
        assert!(scan.stamp(Some(3), 2, None).is_none());
        assert!(scan.stamp(Some(3), 2, Some(u64::MAX)).is_none());
        assert!(scan.stamp(None, 2, Some(1)).is_none());''',1)
v=v.replace('''        let (items, index) = super::model::selection(items, Some(&self.current()));
        if let Some(index) = index {''','''        let (items, index, stamp) = if let Some(stamp) = stamp {
            let (items, index, stable) = super::model::selection_certified(items, Some(&self.current()), stamp.memo());
            (items, index, stable.then_some(stamp))
        } else {
            let (items, index) = super::model::selection(items, Some(&self.current()));
            (items, index, None)
        };
        if let Some(index) = index {''',1)
test='''    #[test]
    fn selection_certificate_observes_memo_evictions_and_unresolved_data() {
        let data = |id: &str, first: &str| MediaItem {
            id: id.into(),
            kind: MediaKind::Image,
            mime: "image/png".into(),
            uri: format!("data:image/png;base64,{first}{}", "AAAA".repeat(20)).into(),
            name: None,
            path: None,
            source: None,
            location: None,
        };
        let evict = |prefix: &str| {
            let before = key_epoch();
            for index in 0..=1024 {
                content_key(&data(&format!("{prefix}-{index}"), "AAAA")).unwrap();
                if key_epoch() != before {
                    return;
                }
            }
            panic!("expected memo eviction");
        };
        evict("initial");
        let a = data("collision", "QUJD");
        let b = data("collision", "REVG");
        assert_eq!(a.uri.len(), b.uri.len());
        assert_eq!(&a.uri[a.uri.len() - 64..], &b.uri[b.uri.len() - 64..]);
        let hash = content_key(&a).unwrap();
        let reference = MediaItem { uri: hash.replacen("sha256:", "media:", 1).into(), id: "ref".into(), ..a.clone() };
        let before = key_epoch();
        let (items, index, stable) = selection_certified(vec![b.clone(), reference.clone()], Some(&b), key_epoch().unwrap());
        assert!(stable);
        assert_eq!(items.len(), 1);
        assert_eq!(index, Some(0));
        assert_eq!(before, key_epoch());
        evict("external");
        let (items, index, stable) = selection_certified(vec![b.clone(), reference.clone()], Some(&b), key_epoch().unwrap());
        assert!(stable);
        assert_eq!(items.len(), 2);
        assert_eq!(index, Some(0));
        assert_ne!(before, key_epoch());
        let invalid = data("malformed", "!AAA");
        let valid = data("malformed", "AAAA");
        let before = key_epoch();
        let (_, _, stable) = selection_certified(vec![invalid.clone()], Some(&invalid), key_epoch().unwrap());
        assert!(!stable);
        let valid_hash = content_key(&valid).unwrap();
        assert_eq!(before, key_epoch(), "an insert, not a clear");
        assert_eq!(content_key(&invalid).unwrap(), valid_hash, "the existing approximate key can now hit");
        let selected_only = data("unresolved-selected", "!AAA");
        let (_, index, stable) = selection_certified(vec![valid.clone()], Some(&selected_only), key_epoch().unwrap());
        assert_eq!(index, None);
        assert!(!stable);
        let before = key_epoch();
        let many = (0..=1024).map(|index| data(&format!("self-{index}"), "AAAA")).collect();
        let (_, _, stable) = selection_certified(many, None, key_epoch().unwrap());
        assert!(!stable, "selection cleared its own memo");
        assert_ne!(before, key_epoch());
    }

'''
m=m.replace('    #[test]\n    fn streaming_data_uri_digest_matches_the_existing_decoder()',test+'    #[test]\n    fn streaming_data_uri_digest_matches_the_existing_decoder()',1)
for name,x in [('model.rs',m),('scan.rs',s),('viewer.rs',v)]:
 old=d/name;new=d/(name+'.new');new.write_text(x)
 p='packages/cli-rs/crates/tui/src/media/'+name
 out=subprocess.run(['git','diff','--no-index','--',str(old),str(new)],capture_output=True,text=True).stdout.splitlines(True)
 ob=subprocess.check_output(['git','hash-object',str(old)],text=True).strip();nb=subprocess.check_output(['git','hash-object',str(new)],text=True).strip()
 out[:4]=[f'diff --git a/{p} b/{p}\n',f'index {ob}..{nb} 100644\n',f'--- a/{p}\n',f'+++ b/{p}\n']
 with open(d/'candidate-v2-delta.patch','w' if name=='model.rs' else 'a')as f:f.writelines(out)
