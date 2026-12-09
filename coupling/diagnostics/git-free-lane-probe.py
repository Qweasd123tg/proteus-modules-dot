#!/usr/bin/env python3
"""Instrument only the candidate-slot predicate inside the exact graph source."""
from pathlib import Path
import subprocess, sys
rustc=sys.argv[1]
files=["before", "after"]
for f in files:
    s=Path(f+".rs").read_text()
    needle=".position(|slot| matches!(slot.active, Lane::Empty))"
    assert s.count(needle)==1
    s=s.replace(needle, ".position(|slot| { VISITS.fetch_add(1,std::sync::atomic::Ordering::Relaxed); matches!(slot.active,Lane::Empty) })")
    s += '''
static VISITS: std::sync::atomic::AtomicUsize = std::sync::atomic::AtomicUsize::new(0);
fn main() {
    use std::sync::atomic::Ordering::Relaxed;
    let n = 2048;
    let names: Vec<_> = (0..n).map(|i| format!("P{i}")).collect();
    let mut g = Graph::default();
    g.add("octopus", names.iter().map(String::as_str));
    assert_eq!(g.lanes.len(), n);
    assert_eq!(g.commits, [(0,0)]);
    let wide=VISITS.swap(0,Relaxed);
    // Independent tips in a partial log can each have a parent outside that log.
    let mut partial = Graph::default();
    for n in &names { partial.add(n, ["not loaded"]); }
    assert_eq!(partial.lanes.len(), n);
    let partial_count=VISITS.swap(0,Relaxed);
    assert_eq!(wide,EXPECTED);
    assert_eq!(partial_count,EXPECTED);
    println!("2048-parent merge {wide} slot visits; 2048 independent tips {partial_count} slot visits");
}'''.replace("EXPECTED", "n*(n-1)/2" if f=="before" else "n-1")
    out=Path(f+"-probe.rs"); out.write_text(s)
    subprocess.run([rustc,"--edition=2024","-Dwarnings", "-Copt-level=1",out,"-o",f+"-probe"],check=True)
    subprocess.run(["./"+f+"-probe"],check=True)
