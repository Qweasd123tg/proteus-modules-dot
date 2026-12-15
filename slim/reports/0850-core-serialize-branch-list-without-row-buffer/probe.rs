#![allow(dead_code)]
extern crate self as proteus_contracts;

pub mod git_support {
    // The exact Git launcher requests this unrelated helper only for status or diff.
    // A harness must not succeed if another command starts using that code path.
    pub fn protect_readonly_git(_: &mut std::process::Command) -> anyhow::Result<()> {
        panic!("fixture must run only repository/branch-read commands")
    }
}
mod workspace;
mod measuring {
    use std::alloc::{GlobalAlloc, Layout, System};
    use std::cell::Cell;

    #[derive(Clone, Copy, Default)]
    pub struct Stats {
        pub calls: usize,
        pub requested: usize,
        pub delta: i64,
        pub peak: i64,
    }
    thread_local! {
        static CURRENT: Cell<Option<Stats>> = const { Cell::new(None) };
    }
    fn record(old:usize,new:usize,request:bool) {
        let _=CURRENT.try_with(|counter| {
            if let Some(mut s)=counter.get() {
                s.calls+=usize::from(request);
                s.requested+=if request {new} else {0};
                s.delta+=new as i64-old as i64;
                s.peak=s.peak.max(s.delta);
                counter.set(Some(s));
            }
        });
    }
    struct Native;
    #[global_allocator]
    static NATIVE:Native=Native;
    unsafe impl GlobalAlloc for Native {
        unsafe fn alloc(&self,layout:Layout)->*mut u8 {
            record(0,layout.size(),true);
            unsafe { System.alloc(layout) }
        }
        unsafe fn alloc_zeroed(&self,layout:Layout)->*mut u8 {
            record(0,layout.size(),true);
            unsafe { System.alloc_zeroed(layout) }
        }
        unsafe fn dealloc(&self,ptr:*mut u8,layout:Layout) {
            record(layout.size(),0,false);
            unsafe { System.dealloc(ptr,layout) }
        }
        unsafe fn realloc(&self,ptr:*mut u8,layout:Layout,new_size:usize)->*mut u8 {
            record(layout.size(),new_size,true);
            unsafe { System.realloc(ptr,layout,new_size) }
        }
    }
    pub fn around<T>(callback:impl FnOnce()->T)->(T,Stats) {
        CURRENT.with(|counter| {
            assert!(counter.replace(Some(Stats::default())).is_none());
            let answer=callback();
            (answer,counter.take().unwrap())
        })
    }
}
fn main() {
    let fixture = std::env::args_os().nth(1).unwrap();
    workspace::git::exercise(std::path::Path::new(&fixture));
}
