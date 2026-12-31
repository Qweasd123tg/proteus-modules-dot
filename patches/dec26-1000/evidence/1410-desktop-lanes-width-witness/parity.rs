#![allow(dead_code)]
use std::sync::Arc;
mod icons { pub fn known_icon(_:Option<&str>)->anyhow::Result<()> {Ok(())} }
mod control;
mod tone;
pub(crate) mod lanes;
mod declarative {pub(crate) use crate::lanes;}
use lanes::{Row,Segment};
fn measured_width(rows: &[Arc<Row>]) -> usize {
    if rows.len() < 512 {
        return rows.iter().map(|r| r.width()).max().unwrap_or(1);
    }
    let mut maximum = 1;
    for row in rows {
        let width = row.width();
        if width == crate::declarative::lanes::LANES {
            return width;
        }
        maximum = maximum.max(width);
    }
    maximum
}

fn old_width(rows:&[Arc<Row>])->usize {rows.iter().map(|row|row.width()).max().unwrap_or(1)}
fn rng(state:&mut u64,max:usize)->usize {*state=state.wrapping_mul(6364136223846793005).wrapping_add(1);((*state>>32) as usize)%max}
fn main() {
 let columns=[lanes::Column{label:"Graph".into(),kind:lanes::ColumnKind::Graph,weight:1.0}];
 let mut state=123456789;
 let mut cases=0; let mut rejected=0;
 for n in [0,1,2,100,510,511,512,513,700,1024,3200] {
   for variant in 0..144 {
     let cap=if variant%3==0{63}else if variant%3==1{64}else{1+rng(&mut state,64)};
     let widest=if n==0{0}else{rng(&mut state,n)};
     let mut rows:Vec<Arc<Row>>=(0..n).map(|i|{
       let lane=rng(&mut state,cap);
       let mut segments=|| (0..rng(&mut state,8)).map(|_|Segment{from:rng(&mut state,cap),to:rng(&mut state,cap),color:rng(&mut state,8)}).collect::<Vec<_>>();
       let mut up=segments();let mut down=segments();
       let mut lane=lane;
       if i==widest {
         match variant%6 { 0=>lane=63,1=>up.push(Segment{from:63,to:0,color:0}),2=>up.push(Segment{from:0,to:63,color:0}),3=>down.push(Segment{from:63,to:0,color:0}),4=>down.push(Segment{from:0,to:63,color:0}),_=>{} }
       }
       Arc::new(Row{id:format!("c{i}"),lane,color:0,up,down,label:String::new(),refs:Vec::new(),cells:vec![String::new()],github_user_id:None,selected:false,menu:Vec::new(),hint:None})
     }).collect();
     lanes::check(&columns,&rows).unwrap();
     assert_eq!(old_width(&rows),measured_width(&rows));cases+=1;
     if n>=512 {
       let last=Arc::make_mut(&mut rows[n-1]);
       match variant%4{
         0=>last.lane=64,1=>last.up.push(Segment{from:64,to:0,color:0}),2=>last.down.push(Segment{from:0,to:64,color:0}),_=>last.color=8
       }
       assert!(lanes::check(&columns,&rows).is_err());rejected+=1;
     }
   }
 }
 println!("{cases} exact validated width cases; {rejected} rejected malformed tails, including cap witness earlier");
}
