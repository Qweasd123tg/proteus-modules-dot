use std::hint::black_box;
use part_snapshot_tests::{fence,tool};
fn memory()->(u64,u64){let s=std::fs::read_to_string("/proc/self/status").unwrap();let val=|k:&str|s.lines().find_map(|l|l.strip_prefix(k)).unwrap().split_whitespace().next().unwrap().parse().unwrap();(val("VmHWM:"),val("VmRSS:"))}
#[inline(never)]fn old_view(slot:&RefCell<Option<Part>>){let part=slot.borrow().clone().expect("a part to view");black_box(&part);}
#[inline(never)]fn new_view(slot:&RefCell<Option<PartSnapshot>>){let part=PartSnapshot::for_view(slot);black_box(&*part);}
#[inline(never)]fn old_update(slot:&RefCell<Option<Part>>, part:Part) -> bool {
 let phase=part.phase();let previous=slot.replace(Some(part));
 if previous.as_ref()==slot.borrow().as_ref(){return false}
 !previous.is_some_and(|p|p.phase()==phase)
}
#[inline(never)]fn new_update(slot:&RefCell<Option<PartSnapshot>>,part:Part)->bool{
 let(equal,same_phase)=PartSnapshot::replace(slot,part);
 !equal&&!same_phase
}
fn main(){
 let a:Vec<_>=std::env::args().collect();let old=a[1]=="old";let size:usize=a[2].parse().unwrap();let kind=&a[3];let path=&a[4];let n:usize=a[5].parse().unwrap();
 let make=if kind=="fence"{fence}else{tool};
 let original=make("x".repeat(size),true);let revised=make("y".repeat(size),true);let opposite=make("z".repeat(size),false);
 let old_slot=RefCell::new(if old{Some(original.clone())}else{None});
 let new_slot=RefCell::new(if !old{Some(PartSnapshot::Owned(original.clone()))}else{None});
 let before=memory();let start=std::time::Instant::now();
 for i in 0..n{
  if old{
   match path.as_str(){
    "view"=>old_view(&old_slot),
    "stream"=>{let next=if i%2==0{&revised}else{&original};black_box(old_update(&old_slot,black_box(next).clone()));if i%16==15{old_view(&old_slot)}},
    "coalesce"=>{let next=if i%2==0{&revised}else{&original};black_box(old_update(&old_slot,black_box(next).clone()));},
    "direct"=>{let next=if i%2==0{&opposite}else{&original};assert!(old_update(&old_slot,black_box(next).clone()));old_view(&old_slot)},
    _=>panic!()
   }
  }else{
   match path.as_str(){
    "view"=>new_view(&new_slot),
    "stream"=>{let next=if i%2==0{&revised}else{&original};black_box(new_update(&new_slot,black_box(next).clone()));if i%16==15{new_view(&new_slot)}},
    "coalesce"=>{let next=if i%2==0{&revised}else{&original};black_box(new_update(&new_slot,black_box(next).clone()));},
    "direct"=>{let next=if i%2==0{&opposite}else{&original};assert!(new_update(&new_slot,black_box(next).clone()));new_view(&new_slot)},
    _=>panic!()
   }
  }
 }
 let ns=start.elapsed().as_nanos();let after=memory();println!("{ns} {} {} {} {} {} {}",before.0,before.1,after.0,after.1,std::mem::size_of::<Option<Part>>(),std::mem::size_of::<Option<PartSnapshot>>());
}
