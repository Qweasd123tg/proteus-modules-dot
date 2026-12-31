use std::hint::black_box;
fn anon()->usize {std::fs::read_to_string("/proc/self/smaps_rollup").unwrap().lines().find(|l|l.starts_with("Pss_Anon:")).unwrap().split_whitespace().nth(1).unwrap().parse().unwrap()}
macro_rules! run {($tabs:ident)=>{
 use $tabs::{TabLayout,ChatSpaces,ClosedTab,PaneId};
 let mut live=TabLayout::default();live.open("chat:/one", |_|false);live.open("chat:/two", |_|false);
 for i in 0..1024 {
   let id=format!("files:/workspace/{i:04}/{}", "a".repeat(128));
   live.open(&id, |_|false);live.close(&id);
 }
 let before=anon();let mut spaces=ChatSpaces::from_layout(live.clone());let saved=anon();
 let mut layout=live.clone();layout.retain(|_|true);layout.activate(PaneId(0),"chat:/one");
 spaces.save_active(layout.clone());let transient=anon();
 live=layout;let after=anon();
 let count=live.closed_ids().count();let sum=live.closed_ids().map(str::len).sum::<usize>();
 println!("{before},{saved},{transient},{after},{count},{sum},{}",std::mem::size_of::<ClosedTab>());
 black_box(live);black_box(spaces);
}}
fn main(){if std::env::args().nth(1).unwrap()=="old"{run!(tabs_old);}else{run!(tabs_new);}}
