#![allow(dead_code)]
#[path = "A/exact.rs"] mod a;
#[path = "B/exact.rs"] mod b;
#[path = "A/instrumented.rs"] mod ia;
#[path = "B/instrumented.rs"] mod ib;

macro_rules! to_id {
    ($library:ident, $n:expr) => {{
        match $n {
            0 => $library::ActivityId::Approval("same".into()),
            1 => $library::ActivityId::Approval("b".into()),
            2 => $library::ActivityId::Question("same".into()),
            3 => $library::ActivityId::Extension("same"),
            4 => $library::ActivityId::Question("not-in-list".into()),
            _ => unreachable!(),
        }
    }}
}
macro_rules! cmp {
    ($library:ident, $before:expr, $next:expr, $selected:expr, $render:expr) => {{
        let result = $library::run(
            $before.iter().map(|&n| to_id!($library,n)).collect(),
            $next.iter().map(|&n| to_id!($library,n)).collect(),
            $selected.map(|n|to_id!($library,n)),
            $render
        );
        let code = |x| match x {
            $library::ActivityId::Approval(n) if n=="same"=>0,
            $library::ActivityId::Approval(_)=>1,
            $library::ActivityId::Question(n) if n=="same"=>2,
            $library::ActivityId::Extension(_)=>3,
            $library::ActivityId::Question(_)=>4,
        };
        (result.0.map(code),result.1.map(code),result.2.into_iter().map(code).collect::<Vec<_>>())
    }}
}
fn all_lists() -> Vec<Vec<usize>> {
    let mut result=vec![vec![]];
    for len in 1..=4 {
        for val in 0..4_usize.pow(len) {
            result.push((0..len).map(|pos|val/(4_usize.pow(pos))%4).collect());
        }
    }
    result
}
#[test]
fn all_small_before_and_after_render_orders_preserve_selection_and_pending_target(){
    let lists=all_lists();
    let mut checked=0;
    for before in &lists { for next in &lists { for selected in (0..=4).map(Some).chain([None]) { for via_render in [false,true]{
        let a=cmp!(a,before,next,selected,via_render);
        let b=cmp!(b,before,next,selected,via_render);
        assert_eq!(a,b);
        checked+=1;
    }}}}
    eprintln!("combinations={checked}");
}
#[test]
fn new_extension_does_not_trigger_exhaustive_request_lookup_while_a_request_is_open(){
    for render in [false,true] {
        let old=ia::check_calls(1024,render);
        let new=ib::check_calls(1024,render);
        assert_eq!(old-new,524801);
        eprintln!("via_render={render} equality_comparisons={old}->{new}");
    }
}
