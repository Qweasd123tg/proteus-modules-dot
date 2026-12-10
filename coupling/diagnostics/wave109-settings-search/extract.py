from pathlib import Path
for side in ('A','B'):
    source=(Path(side)/"src/ui/settings/search.rs").read_text()
    finder=source[source.index('/// More hits than fit'):source.index('/// Russian names of the pages')]
    if side=='B': finder='use std::borrow::Cow;\n'+finder
    original_tests=source[source.index('    #[::core::prelude::v1::test]\n    fn exact_title'):source.index('    #[::core::prelude::v1::test]\n    fn section_search')]
    prefix='''#[derive(PartialEq,Eq,Debug)]
pub(super) enum PageId {Chat, Extension(String)}
pub(super) struct Installed { manifest: Manifest }
struct Manifest {title:String}
impl Installed { fn id(&self)->&'static str { "fixture" } }
mod spot {
    use super::PageId;
    pub struct Destination {pub spot:Option<String>,pub open:Vec<String>,pub page:PageId}
    impl Destination {pub(super) fn new(page:PageId)->Self {Self {spot:None,open:Vec::new(),page}}}
}
'''
    helpers='''pub(super) fn results(query:&str, corpus:&[(&str,&[&str])]) -> Vec<(String, String, Option<String>)> {
    let mut f=Finder::new(query);
    for (ix, &(title,texts)) in corpus.iter().enumerate() {
        f.add(Hit::new(title, ix.to_string(), PageId::Chat).spot(format!("field:{ix}")),texts);
    }
    f.finish().into_iter().map(|hit|(hit.title,hit.place,hit.target.spot)).collect()
}
pub(super) fn count_miss_case(n:usize,fields:&[&str])->usize{
    let mut f=Finder::new("not_a_match");
    f.add(Hit::new("SEARCH TITLE","",PageId::Chat),fields);
    let hits:Vec<_>=(0..n).map(|_|Hit::new("SEARCH TITLE","",PageId::Chat)).collect();
    let count=crate::count(|| {for hit in hits {f.add(hit,fields);} });
    assert!(f.finish().is_empty());count
}
'''
    (Path(side)/'exact.rs').write_text(prefix+finder+'#[cfg(test)]\nmod tests {use super::*;\n'+original_tests+'\n}\n'+helpers)
