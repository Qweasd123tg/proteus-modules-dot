#![allow(dead_code)]
use std::{sync::Arc,hint::black_box,time::Instant};
use serde_json::json;
mod icons { pub fn known_icon(_:Option<&str>)->anyhow::Result<()> {Ok(())} }
mod control;
mod tone;
mod lanes;
mod graph;
mod inline_list;
use lanes::Row;
// Direct extraction of production measure expression; no benchmark data mutation.
#[inline(never)] fn old_width(rows:&[Arc<Row>])->usize {
  rows.iter().map(|r|r.width()).max().unwrap_or(1)
}
#[inline(never)] fn new_width(rows:&[Arc<Row>])->usize {
  if rows.len() < 512 {
    return rows.iter().map(|r|r.width()).max().unwrap_or(1);
  }
  // This render path only receives validated native lanes. A width of LANES
  // saturates the admitted coordinate space no matter what later rows contain.
  let mut maximum = 1;
  for row in rows {
    let width = row.width();
    if width == lanes::LANES {
      return width;
    }
    maximum = maximum.max(width);
  }
  maximum
}
fn clock()->u64 {let t=rustix::time::clock_gettime(rustix::time::ClockId::ThreadCPUTime);t.tv_sec as u64*1_000_000_000+t.tv_nsec as u64}
fn fixture(n:usize,breadth:usize,start:usize,octopus:bool)->Vec<Arc<Row>> {
    let ids:Vec<_>=(0..n+breadth+1).map(|i|format!("{i:040x}")).collect();
    let parents=(0..n).map(|i| {
        if i<start {vec![ids[i+1].as_str()]}
        else if i==start && octopus && breadth>1 {(i+1..=i+breadth).map(|k|ids[k].as_str()).collect::<Vec<_>>()}
        else {vec![ids[i+breadth].as_str()]}
    }).collect::<Vec<_>>();
    let layout = graph::layout(ids.iter().take(n).map(String::as_str).zip(parents));
    let segment=|s:&graph::Segment|json!({"from":s.from,"to":s.to,"color":s.color});
    let rows=layout.iter().enumerate().map(|(i,r)|json!({
      "id":ids[i], "label":"Update graphical integration", "lane":r.lane, "color":r.color,
      "up":r.up().iter().map(segment).collect::<Vec<_>>(),
      "down":r.down().iter().map(segment).collect::<Vec<_>>(),
      "refs":if i%100==0 {vec![json!({"label":"main","tone":"accent"})]} else {vec![]},
      "cells":["","Update graphical integration","today","Author","abcdef1"],
      "selected":i==12, "menu":[{"label":"View Commit","action":"open_commit","value":ids[i],"icon":"git-commit-horizontal"},{"label":"Keep Commit","action":"keep_commit","value":ids[i],"icon":"pin"},{"label":"Копировать хеш","action":"copy","value":ids[i],"icon":"copy"}]
    })).collect::<Vec<_>>();
    let wire=serde_json::to_string(&rows).unwrap();
    assert!(wire.len()<16*1024*1024,"wire too large {}",wire.len());
    let rows:Vec<Arc<Row>>=serde_json::from_str(&wire).unwrap();
    let columns=serde_json::from_value::<Vec<lanes::Column>>(json!([
      {"label":"Graph","kind":"graph","weight":30.},
      {"label":"Description","kind":"text","weight":37.},
      {"label":"Date","kind":"text","weight":13.},
      {"label":"Author","kind":"person","weight":11.},
      {"label":"Commit","kind":"mono","weight":9.}
    ])).unwrap();
    lanes::check(&columns,&rows).unwrap();
    let first=rows.iter().position(|r|r.width()==lanes::LANES);
    let segments:usize=rows.iter().map(|r|r.up.len()+r.down.len()).sum();
    let spared:usize=if n>=512 {first.map_or(0,|i| rows[i+1..].iter().map(|r|r.up.len()+r.down.len()).sum())} else {0};
    eprintln!("fixture n={n} breadth={breadth} start={start} octopus={octopus} first={first:?} segments={segments} spared={spared} wire={}",wire.len());
    assert_eq!(old_width(&rows),new_width(&rows));
    rows
}
fn run<F:Fn(&[Arc<Row>])->usize>(f:F,rows:&[Arc<Row>],iters:usize)->(f64,f64){
    let c=clock();let t=Instant::now();
    for _ in 0..iters {black_box(f(black_box(rows)));}
    ((clock()-c)as f64/iters as f64/1000.,t.elapsed().as_secs_f64()*1e6/iters as f64)
}
fn main(){
  let cases=[(1,1,0,false),(100,1,0,false),(100,4,0,false),(511,1,0,false),(512,1,0,false),(3200,1,0,false),(3200,4,0,false),(3200,16,0,false),(512,64,0,false),(3200,64,0,false),(3200,64,0,true),(3200,64,1000,true),(3200,63,0,false)];
  for (n,b,start,o) in cases {
    let rows=fixture(n,b,start,o);
    let c=run(old_width,&rows,32).0;
    let iters=(25000./c.max(0.005)).ceil().clamp(32.,100000.) as usize;
    run(old_width,&rows,iters); run(new_width,&rows,iters);
    for i in 0..9 {
      let(a,b2,new)=match i%3 {
        0=>(run(old_width,&rows,iters),run(old_width,&rows,iters),run(new_width,&rows,iters)),
        1=>{let a=run(old_width,&rows,iters);let y=run(new_width,&rows,iters);(a,run(old_width,&rows,iters),y)},
        _=>{let y=run(new_width,&rows,iters);(run(old_width,&rows,iters),run(old_width,&rows,iters),y)}
      };
      println!("{n},{b},{start},{o},{i},{iters},{:.5},{:.5},{:.5},{:.5},{:.5},{:.5}",a.0,b2.0,new.0,a.1,b2.1,new.1);
    }
  }
}
