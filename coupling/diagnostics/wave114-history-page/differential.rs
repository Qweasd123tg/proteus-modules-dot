#![allow(dead_code)]
use std::{cell::Cell, rc::Rc};
#[derive(Clone,Copy)] struct HistoryRange{start:usize,rows:usize,total:usize}
#[derive(Clone,Copy,Debug,PartialEq)] struct ScrollTarget{row:usize,fraction:f32}
#[path="A/exact.rs"] mod a;
#[path="B/exact.rs"] mod b;
mod transcript {
    use super::*;
    pub(super) struct Entry {charge:usize, probes:Rc<Cell<usize>>}
    impl Entry {
        pub(super) fn new(charge:usize,probes:Rc<Cell<usize>>)->Self{Self{charge,probes}}
        pub(super) fn retained_bytes(&self)->usize{self.probes.set(self.probes.get()+1);self.charge}
    }
}
mod stamp { pub(super) fn last_visible(_: &[crate::transcript::Entry])->Option<usize>{None} }
mod row_layout {
    pub(super) struct RowContext;
    impl RowContext {
        pub(super) fn missing<T>(&self,_:usize)->Option<T>{None}
    }
    pub(super) fn row_context(_: &[crate::transcript::Entry],_:bool,_:Option<crate::HistoryRange>,
        _:impl FnOnce(&[crate::transcript::Entry])->Option<usize>)->RowContext {RowContext}
}
#[test]
fn differential_exact_limits_directions_visible_ranges_and_running_budget(){
    const C:usize=8*1024*1024;
    let mut checks=0;
    let mut random=0xa50b81263c_u64;
    for fixture in 0..2500usize {
        let mut pages=Vec::new();
        for i in 0..(fixture%7+1) {
            let size=if fixture%11==0 {0} else {(fixture+37*i)%203};
            let mut page=Vec::new();
            for j in 0..size {
                random=random.wrapping_mul(6364136223846793005).wrapping_add(1);
                let charge=match (fixture+i)%6 {
                    0=>0,1=>(random>>40) as usize,2=>C/(size.max(1)),
                    3 if j==0=>C,4 if j==size/2=>C+1,
                    5 if j>0=>C, _=>(random>>53) as usize,
                };
                page.push(charge)
            }
            pages.push(page);
        }
        for direction in [false,true]{
            for visible in [0..0,0..50,29..171,150..220] {
                let (pa,ta,oa)=a::check(&pages,direction,visible.clone());
                let (pb,tb,ob)=b::check(&pages,direction,visible);
                assert!(pb<=pa);assert_eq!(ta,tb);assert_eq!(oa,ob);
                checks+=1;
            }
        }
    }
    eprintln!("exact_context_trim_sequences={checks}");
}
#[test]
fn oversized_first_row_stops_charging_but_exact_limit_remains_exact(){
    const C:usize=8*1024*1024;
    for older in [true,false]{
        let batch=vec![vec![C+1;50]];
        let (pa,ta,oa)=a::check(&batch,older,49..50);
        let (pb,tb,ob)=b::check(&batch,older,49..50);
        assert_eq!((pa,pb),(50,1));
        assert_eq!(ta,tb);assert_eq!(oa,ob);assert_eq!(ob,[3]);
        let mut exact=vec![0;50];exact[0]=C;
        let (pa,ta,oa)=a::check(&[exact.clone()],older,0..220);
        let (pb,tb,ob)=b::check(&[exact],older,0..220);
        assert_eq!((pa,pb),(50,50));
        assert_eq!(ta,tb);assert_eq!(oa,ob);
    }
    eprintln!("50_rows_after_first_overflow charge_calls=50->1");
}
