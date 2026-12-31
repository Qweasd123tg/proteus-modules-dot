use opencode_api::generated::*;
const GLOBAL:&str="global";
#[derive(Debug,Clone,PartialEq,Eq,Hash,PartialOrd,Ord,Default)]
pub struct Location { pub directory:String,pub workspace_id:Option<String> }
impl Location { pub fn new(directory:impl Into<String>)->Self{Self{directory:directory.into(),workspace_id:None}} }
#[derive(Debug, Clone, PartialEq)]
pub struct Waiting<T> {
    pub info: T,
    pub location: Location,
}
pub(crate) trait Ask: Clone {
    fn id(&self) -> &str;
    /// The session that asks, or [`GLOBAL`].
    fn owner(&self) -> &str;
}
impl Ask for PermissionRequest {
    fn id(&self) -> &str {
        &self.id.0
    }

    fn owner(&self) -> &str {
        self.session_id.as_str()
    }
}
impl Ask for FormInfo {
    fn id(&self) -> &str {
        &self.id.0
    }

    fn owner(&self) -> &str {
        &self.session_id
    }
}
pub(crate) struct Pending<T>{list:Vec<Waiting<T>>}
impl<T> Default for Pending<T>{fn default()->Self{Self{list:vec![]}}}
impl<T:Ask> Pending<T>{
    pub(crate) fn of<'a>(&'a self, owner: &str) -> impl Iterator<Item = &'a Waiting<T>> {
        self.list.iter().filter(move |item| item.info.owner() == owner)
    }
    pub(crate) fn any_member(&self, root: &str, family: &[SessionID], exclude_global: bool) -> bool {
        let mut owners = self
            .list
            .iter()
            .map(|item| item.info.owner())
            .filter(|owner| !exclude_global || *owner != GLOBAL);
        let contains = |owner: &str| owner == root || family.iter().any(|id| id.as_str() == owner);
        if self.list.len() < 64 || family.len() < 64 {
            return owners.any(contains);
        }
        // Keep immediate matches cheap. For two large unrelated sets, do not
        // compare every waiting owner against every family member.
        if owners.by_ref().take(4).any(contains) {
            return true;
        }
        let Some(next) = owners.next() else { return false };
        if contains(next) {
            return true;
        }
        if family.len() <= self.list.len() {
            let members: std::collections::HashSet<&str> = family.iter().map(SessionID::as_str).collect();
            owners.any(|owner| owner == root || members.contains(owner))
        } else {
            let waiting: std::collections::HashSet<&str> = owners.collect();
            waiting.contains(root) || family.iter().any(|member| waiting.contains(member.as_str()))
        }
    }
}
#[cfg(test)]
    #[test]
    fn family_waiting_members_match_old_owner_queries() {
        let where_at = Location::new("/project");
        for size in [0, 1, 5, 63, 64, 65, 256] {
            for count in [0usize, 1, 5, 63, 64, 65, 256] {
                let members: Vec<_> = (0..size).map(|i| SessionID(format!("ses_{i}"))).collect();
                let root = "root";
                for location in [None, Some(0), Some(count / 2), Some(count.saturating_sub(1))] {
                    let mut pending = Pending::<FormInfo>::default();
                    pending.list = (0..count)
                        .map(|i| {
                            let owner = if Some(i) == location {
                                if size == 0 { root.to_owned() } else { members[size - 1].0.clone() }
                            } else if i % 7 == 0 {
                                GLOBAL.to_owned()
                            } else {
                                format!("foreign_{i}")
                            };
                            Waiting {
                                info: FormInfo {
                                    id: FormID(format!("form_{i}")),
                                    session_id: owner,
                                    ..Default::default()
                                },
                                location: where_at.clone(),
                            }
                        })
                        .collect();
                    // Include duplicates in the actual stored family and a root that may
                    // be an odd sentinel. Compare against the former Vec existence path.
                    let mut family = members.clone();
                    if size > 0 {
                        family.extend([members[0].clone(), SessionID(root.to_owned()), SessionID(GLOBAL.to_owned())]);
                    }
                    for exclude_global in [false, true] {
                        let expected = std::iter::once(root).chain(family.iter().map(SessionID::as_str).filter(|id| *id != root))
                            .any(|id| !pending.of(id).filter(|_| !exclude_global || id != GLOBAL).collect::<Vec<_>>().is_empty());
                        assert_eq!(pending.any_member(root, &family, exclude_global), expected);
                        let expected_global = std::iter::once(GLOBAL).chain(family.iter().map(SessionID::as_str).filter(|id| *id != GLOBAL))
                            .any(|id| !pending.of(id).filter(|_| !exclude_global || id != GLOBAL).collect::<Vec<_>>().is_empty());
                        assert_eq!(pending.any_member(GLOBAL, &family, exclude_global), expected_global);
                    }
                }
            }
        }
    }
#[inline(never)] fn before(p:&Pending<PermissionRequest>,q:&Pending<FormInfo>,root:&str,family:&[SessionID])->u8 {
 let members=||std::iter::once(root).chain(family.iter().map(SessionID::as_str).filter(|id|*id!=root));
 if members().any(|id| !p.of(id).map(|item|&item.info).collect::<Vec<_>>().is_empty()){1}
 else if members().any(|id| !q.of(id).filter(|_|id!=GLOBAL).collect::<Vec<_>>().is_empty()){2}else{0}
}
#[inline(never)] fn after(p:&Pending<PermissionRequest>,q:&Pending<FormInfo>,root:&str,family:&[SessionID])->u8{
 if p.any_member(root,family,false){1}else if q.any_member(root,family,true){2}else{0}
}
fn main(){
 let args:Vec<_>=std::env::args().collect();let choice=&args[1];let n:usize=args[2].parse().unwrap();let m:usize=args[3].parse().unwrap();let scenario=&args[4];let loops:usize=args[5].parse().unwrap();
 let family:Vec<_>=(0..n).map(|i|SessionID(format!("ses_{i:08}"))).collect();let root="ses_root";
 let owners=(0..m).map(|i| if scenario=="root"&&i==0 {root.to_owned()} else if scenario=="late"&&i+1==m&&n!=0{family[n-1].0.clone()} else if scenario=="global"{GLOBAL.to_owned()}else{format!("foreign_{i:08}")}).collect::<Vec<_>>();
 let p=Pending{list: if scenario=="forms"||scenario=="global"{vec![]}else{owners.iter().enumerate().map(|(i,owner)|Waiting{info:PermissionRequest{id:PermissionID(format!("p{i}")),session_id:SessionID(owner.clone()),..Default::default()},location:Location::new("/project")}).collect()}};
 let q=Pending{list: if scenario=="forms"||scenario=="global"{owners.iter().enumerate().map(|(i,owner)|Waiting{info:FormInfo{id:FormID(format!("f{i}")),session_id:owner.clone(),..Default::default()},location:Location::new("/project")}).collect()}else{vec![]}};
 assert_eq!(before(&p,&q,root,&family),after(&p,&q,root,&family));
 let f=if choice=="old"{before}else{after};let start=std::time::Instant::now();
 for _ in 0..loops{std::hint::black_box(f(std::hint::black_box(&p),std::hint::black_box(&q),std::hint::black_box(root),std::hint::black_box(&family)));}
 println!("{}",start.elapsed().as_nanos());
}
