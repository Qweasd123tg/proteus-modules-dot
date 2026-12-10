#![allow(dead_code)]
#[path="A/exact.rs"] mod a;
#[path="B/exact.rs"] mod b;
#[path="A/metered.rs"] mod ia;
#[path="B/metered.rs"] mod ib;

#[test]
fn same_fold_slots_order_and_focus_targets_across_nested_reveals() {
    let mut shapes=0;
    for seed in 0..400 {
        for limit in [0,1,2,4,7,16,32,512] {
            for open in [false,true] {
                for before in [false,true] {
                    assert_eq!(a::from_seed(seed,limit,open,before),b::from_seed(seed,limit,open,before));
                    shapes+=1;
                }
            }
        }
    }
    eprintln!("nested_shapes={shapes}");
}
#[test]
fn abandoned_outer_fold_only_walks_until_first_row_over_limit() {
    let n=32;
    let a=ia::visits(n,false);
    let b=ib::visits(n,false);
    assert_eq!((a,b),(1056,33));
    assert_eq!(ia::visits(n,true),ib::visits(n,true));
    eprintln!("over_budget_visits={a}->{b}");
}
