use std::hint::black_box;
use std::time::Instant;
use std::hash::{Hash,Hasher};
use std::collections::hash_map::DefaultHasher;
macro_rules! run {
 ($tabs:ident,$n:expr,$width:expr,$mode:expr,$reps:expr)=>{
  {
    use $tabs::{TabLayout,ChatSpaces,PaneId};
    let mut live=TabLayout::default();
    live.open("chat:/one", |_|false);
    live.open("chat:/two", |_|false);
    for i in 0..$n{
      let id=format!("files:/workspace/{i:04}/{}", "a".repeat($width));
      live.open(&id, |_|false);
      live.close(&id);
    }
    let mut spaces=if $mode=="standalone" || $mode=="display"{ChatSpaces::default()}else{ChatSpaces::from_layout(live.clone())};
    let start=Instant::now();
    for i in 0..$reps{
      if $mode=="display" {
        let mut display=live.display_snapshot();display.retain(|_|true);black_box(display);
      }else if $mode=="standalone" {
        if i%2==0{live.close("chat:/two")}else{let tab=live.take_closed(|_|true).unwrap();live.restore_closed(&tab);}
      }else{
        // Exact live layout/saved area ownership transitions in Workspace::update_tabs.
        let mut layout=live.clone();
        layout.retain(|_|true);
        if $mode=="focus"{layout.activate(PaneId(0), if i%2==0{"chat:/one"}else{"chat:/two"});}
        else if $mode=="close" {
          if i%2==0{layout.close("chat:/two")}else{let tab=layout.take_closed(|_|true).unwrap();layout.restore_closed(&tab);}
        }else{panic!()}
        spaces.save_active(layout.clone());
        live=layout;
      }
      black_box(&live);black_box(&spaces);
    }
    let t=start.elapsed().as_nanos()/$reps as u128;
    let mut hash=DefaultHasher::new();
    serde_json::to_vec(&live).unwrap().hash(&mut hash);
    for id in live.closed_ids(){id.hash(&mut hash);}
    println!("{t},{}",hash.finish());
  }
 };
}

fn main(){
 let a:Vec<_>=std::env::args().collect();
 let n=a[1].parse::<usize>().unwrap();let width=a[2].parse::<usize>().unwrap();let mode=a[3].as_str();let reps=a[4].parse::<usize>().unwrap();
 run!(tabs_old,n,width,mode,reps);run!(tabs_new,n,width,mode,reps);
 for i in 0..9{
   if i%2==0{
     println!("old,{i}");run!(tabs_old,n,width,mode,reps);
     println!("old,{i}");run!(tabs_old,n,width,mode,reps);
     println!("new,{i}");run!(tabs_new,n,width,mode,reps);
   }else{
     println!("new,{i}");run!(tabs_new,n,width,mode,reps);
     println!("old,{i}");run!(tabs_old,n,width,mode,reps);
     println!("old,{i}");run!(tabs_old,n,width,mode,reps);
   }
 }
}
