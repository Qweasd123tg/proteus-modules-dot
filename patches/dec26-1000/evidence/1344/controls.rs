#![allow(dead_code)]
mod inline_list;mod shared;mod old;mod new;
use shared::{InspectorFile,file_status,line_counts};
use std::{hint::black_box,time::Instant,collections::HashSet};
use proteus_extension::{Value,json};
fn fixture(n:usize,root:&str,branches:usize)->Vec<InspectorFile>{
 let mut out=(0..n).map(|i| InspectorFile{
  path:if branches==0{format!("{root}/file-{i:08}.rs")}else{format!("{root}/part-{:04}/file-{i:08}.rs",i%branches)},
  status:if i%5==0{"deleted"}else{"modified"}.into(),
  lines:(i%7!=0).then_some((i as u64%17,i as u64%11))
 }).collect::<Vec<_>>();
 out.sort_by(|a,b|a.path.split('/').cmp(b.path.split('/')));
 out
}
fn as_legacy(files:&[InspectorFile])->Vec<Value>{
 files.iter().map(|f|{
  let mut v=json!({"path":f.path,"status":f.status});
  if let Some((a,d))=f.lines{v["added"]=json!(a);v["deleted"]=json!(d);}
  v
 }).collect()
}
fn paired(name:&str,loops:usize,mut a:impl FnMut(),mut b:impl FnMut()){
 for pair in 0..9{
  let mut out=[0.;2];
  for j in 0..2{
   let first=(pair+j)%2==0;let start=Instant::now();
   for _ in 0..loops{if first{a()}else{b()}}
   out[!first as usize]=start.elapsed().as_nanos()as f64/loops as f64;
  }
  println!("{name} {pair} {:.2} {:.2}",out[0],out[1]);
 }
}
fn main(){
 let mut late=fixture(8192,"src",0);late.swap(8190,8191);
 for (name,files) in [("shared-typed",fixture(8192,"src",0)),("deep-typed",fixture(8192,"архив/α β/vendor/generated/sources",0)),("late-typed",late)]{
  for pair in 0..11{
   let timing=|aa:bool|-> [f64;2]{
    let mut out=[0.;2];
    for j in 0..2{
     let first=(pair+j)%2==0;let start=Instant::now();
     for _ in 0..8{black_box(if first||aa{old::phase(black_box(&files),None,None)}else{new::phase(black_box(&files),None,None)});}
     out[!first as usize]=start.elapsed().as_nanos()as f64/8.;
    }
    out
   };
   let (aa,ab)=if pair%2==0{(timing(true),timing(false))}else{let ab=timing(false);(timing(true),ab)};
   println!("{name} {pair} {:.2} {:.2} {:.2} {:.2}",aa[0],aa[1],ab[0],ab[1]);
  }
 }
}
