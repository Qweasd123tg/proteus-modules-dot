use gpui_shared_string::SharedString;
use std::hint::black_box;
use std::time::Instant;
include!("types.rs");
mod old {use super::*;include!("old.rs");}
mod new {use super::*;include!("new.rs");}
fn eq_case(options:&[Choice<usize>], queries:&[String]){
 let mut previous=None;let mut actual=Vec::new();
 for raw in queries{
    let query=raw.trim().to_lowercase();
    new::rematch(options,&query,previous.as_deref(),&mut actual);
    let expected=old::matching(options,&query);
    assert_eq!(actual,expected,"{raw:?}");
    assert_eq!(actual.capacity(),expected.capacity(),"retained capacity {raw:?}");
    previous=(query.len()<=256).then_some(query);
 }
}
fn sample(n:usize,kind:&str)->Vec<Choice<usize>>{
 (0..n).map(|i|{
   let (label,group)=match kind{
    "branch"=> {
      let label=if i%80==0 {format!("feature/proteus-unique-{i:04}/migration")}else{format!("feature/team-{}/release-2026-{i:04}",i%50)};
      (label,None)
    },
    "unicode"=>{
      let label=if i%80==0 {format!("Астра ΟΣ İ Proteus-unique-{i:04}")}else{format!("Локальный модуль Обычный ΘΕΣΣΑΛΟΝΙΚΗ {i:04}")};
      (label,Some(if i%4==0{"ΟPENAI"}else{"Провайдер / ΟΣ"}.into()))
    },
    _=>{
      let label=if i%80==0 {format!("provider/proteus-unique-{i:04}")}else{format!("model-{i:04}-version-2026-12")};
      (label,Some(format!("Provider {}",i/50).into()))
    },
   };
   Choice{label:label.into(),value:i,selected:i==7,group}
 }).collect()
}
fn check(){
 let mut seed=1u64;
 let rnd=|seed:&mut u64|{*seed=seed.wrapping_mul(6364136223846793005).wrapping_add(1);*seed};
 let words=["foo","ΟΣ","ΟΣA","İ","i\u{307}","Астра","ß"," \t ","\u{2003}","é","e\u{301}","bar","β","b","\n",""];
 let mut checked=0;
 for _ in 0..2000{
   let n=(rnd(&mut seed)%64) as usize;
   let mut options:Vec<_>=(0..n).map(|i|{
       let label=format!("{} {} {}",words[(rnd(&mut seed)%16)as usize],words[(rnd(&mut seed)%16)as usize],words[(rnd(&mut seed)%16)as usize]);
       let group=if rnd(&mut seed)%3==0 {None}else{Some(words[(rnd(&mut seed)%16)as usize].into())};
       Choice{label:label.into(),value:i,selected:i==0,group}
   }).collect();
   let mut queries=vec![String::new()];let mut query=String::new();
   for _ in 0..30{
     match rnd(&mut seed)%4{
      0=>{query.pop();},1=>query.clear(),_=>query.push_str(words[(rnd(&mut seed)%16)as usize])
     };
     queries.push(query.clone());
   }
   eq_case(&options,&queries);checked+=queries.len();
   options.reverse();
   eq_case(&options,&queries);checked+=queries.len();
 }
 for kind in ["branch","unicode","model"] {
  let mut options=sample(5000,kind);
  let queries=["","p","pr","pro","prot","prote","proteu","proteus","proteus-","proteus-u","proteus-unique","proteus-uniqu","proteus-unique-","proteus-unique-0","proteus-unique-00","proteus-unique-000","proteus-unique-0000","proteus-unique-0000x","proteus-unique-0000xy","", "ΟΣ","ΟΣA", "İ"].map(str::to_owned);
  eq_case(&options,&queries);checked+=queries.len();
  options.reverse();eq_case(&options,&queries);checked+=queries.len();
  let mut a=old::matching(&options,"");
  new::rematch(&options,"",None,&mut a);
  assert_eq!(a,old::matching(&options,""));
 }
 println!("checked={checked}");
}
fn ticks()->u64{
 let s=std::fs::read_to_string("/proc/self/stat").unwrap();
 let fields:Vec<_>=s.rsplit_once(") ").unwrap().1.split_whitespace().collect();
 fields[11].parse::<u64>().unwrap()+fields[12].parse::<u64>().unwrap()
}
fn bench(n:usize,kind:&str,scenario:&str,side:&str,reps:usize){
 let options=sample(n,kind);
 let queries:Vec<String>=match scenario{
 "narrow"=>["","p","pr","pro","prot","prote","proteu","proteus","proteus-","proteus-u","proteus-un","proteus-uni","proteus-uniq","proteus-unique","proteus-unique-0","proteus-unique-00","proteus-unique-000","proteus-unique-0000"].map(str::to_owned).to_vec(),
 "broad"=>["","m","mo","mod","mode","model","mode","mod","mo","m",""].map(str::to_owned).to_vec(),
 "delete"=>["proteus-unique-0000","proteus-unique-000","proteus-unique-00","proteus-unique-0","proteus-unique","proteus","prot",""].map(str::to_owned).to_vec(),
 "unicode"=>["","Ο","ΟΣ","ΟΣ ","ΟΣ A","ΟΣA","İ","i","i\u{307}","", "А", "Ас","Аст","Астр","Астра"].map(str::to_owned).to_vec(),
 _=>panic!()
 };
 let cpu=ticks();
 let start=Instant::now();
 for _ in 0..reps{
   let mut previous=None;
   let mut matches=Vec::new();
   for raw in &queries{
     let q=black_box(raw).trim().to_lowercase();
     if side=="old"{
       matches=Vec::new();
       matches=old::matching(black_box(&options),&q);
       black_box(&matches);
     }else{
       if options.len() < 128 {
         matches=Vec::new();
         matches=new::matching(black_box(&options),&q);
       }else{
         new::rematch(black_box(&options),&q,previous.as_deref(),&mut matches);
       }
       previous=(options.len()>=128 && q.len()<=256).then_some(q);
       black_box(&matches);
     }
   }
   black_box(matches);
 }
 println!("{},{}",start.elapsed().as_nanos()/reps as u128,ticks()-cpu);
}
fn main(){
 let a:Vec<_>=std::env::args().collect();
 if a[1]=="check"{check();}else{bench(a[2].parse().unwrap(),&a[3],&a[4],&a[1],a[5].parse().unwrap())}
}
