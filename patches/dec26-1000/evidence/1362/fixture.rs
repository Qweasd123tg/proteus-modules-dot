use std::{cell::RefCell,rc::Rc};
use opencode_plugin_abi::claim::{Part,FencePart,ToolPart,State};
enum PartSnapshot {
    Owned(Part),
    Shared(Rc<Part>),
}

impl PartSnapshot {
    fn part(&self) -> &Part {
        match self {
            Self::Owned(part) => part,
            Self::Shared(part) => part,
        }
    }

    fn replace(slot: &RefCell<Option<Self>>, part: Part) -> (bool, bool) {
        let mut slot = slot.borrow_mut();
        let previous = slot.as_ref().map(Self::part);
        let equal = previous == Some(&part);
        let same_phase = previous.is_some_and(|previous| previous.phase() == part.phase());
        *slot = Some(Self::Owned(part));
        (equal, same_phase)
    }

    fn for_view(slot: &RefCell<Option<Self>>) -> Rc<Part> {
        let mut slot = slot.borrow_mut();
        match slot.as_ref().expect("a part to view") {
            Self::Shared(part) => part.clone(),
            Self::Owned(_) => {
                let Some(Self::Owned(part)) = slot.take() else { unreachable!() };
                let part = Rc::new(part);
                *slot = Some(Self::Shared(part.clone()));
                part
            }
        }
    }
}

mod part_snapshot_tests {
    use super::*;

    pub fn fence(code: String, streaming: bool) -> Part {
        Part::Fence(FencePart {
            language: "probe".into(),
            info: "probe,custom".into(),
            code,
            streaming,
            closed: !streaming,
        })
    }

    pub fn tool(input: String, permission: bool) -> Part {
        Part::Tool(Box::new(ToolPart {
            session: "ses_x".into(),
            message: "msg_y".into(),
            state: State::Pending,
            permission,
            tool: serde_json::from_value(serde_json::json!({
                "type":"tool","name":"read","id":"call_1","executed":true,
                "time":{"created":42}, "state":{"status":"streaming","input":input}
            }))
            .unwrap(),
        }))
    }

    #[test]
    fn claimed_part_snapshot_keeps_old_revision_while_host_replaces_it() {
        for make in [fence as fn(String, bool) -> Part, tool] {
            for size in [0, 64, 262144] {
                let old = make("β".repeat(size), true);
                let next = make("x".repeat(size + 1), false);
                let slot = RefCell::new(Some(PartSnapshot::Owned(old.clone())));
                let snapshot = PartSnapshot::for_view(&slot);
                assert_eq!(&*snapshot, &old);
                assert!(Rc::ptr_eq(&snapshot, &PartSnapshot::for_view(&slot)));

                // No borrow is held across a plugin view: a host callback can
                // replace the newest revision while the old view still reads it.
                assert_eq!(PartSnapshot::replace(&slot, next.clone()), (false, false));
                assert_eq!(&*snapshot, &old);
                assert_eq!(slot.borrow().as_ref().map(PartSnapshot::part), Some(&next));
                let current = PartSnapshot::for_view(&slot);
                assert_eq!(&*current, &next);
                assert_ne!(current.phase(), snapshot.phase());
                assert!(!Rc::ptr_eq(&current, &snapshot));
                assert_eq!(Rc::strong_count(&snapshot), 1);
            }
        }
    }

    #[test]
    fn claimed_part_replacement_keeps_equality_phase_and_newest_snapshot() {
        for make in [fence as fn(String, bool) -> Part, tool] {
            let slot = RefCell::new(None);
            let mut previous = None;
            // Same logical revision, changed bytes with same phase, phase
            // change, then another change with the new phase. Occasionally a
            // view takes ownership, as after a paint or an immediate phase.
            for (index, (code, phase)) in [
                ("abc", true), ("abc", true), ("abd", true), ("abd", false),
                ("abd", false), ("abc", false), ("abc", true),
            ].into_iter().enumerate() {
                let part = make(code.into(), phase);
                let expect = (
                    previous.as_ref() == Some(&part),
                    previous.as_ref().is_some_and(|old: &Part| old.phase() == part.phase()),
                );
                assert_eq!(PartSnapshot::replace(&slot, part.clone()), expect);
                assert_eq!(slot.borrow().as_ref().map(PartSnapshot::part), Some(&part));
                if index % 2 == 0 {
                    assert_eq!(&*PartSnapshot::for_view(&slot), &part);
                }
                previous = Some(part);
            }
        }
    }

}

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
