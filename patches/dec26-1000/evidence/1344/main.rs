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
 let mut cases=vec![
 ("shared-8192",fixture(8192,"src",0),None),
 ("deep-8192",fixture(8192,"архив/α β/vendor/generated/sources",0),None),
 ("branch-8192",fixture(8192,"src",64),None),
 ("shared-512",fixture(512,"src",0),None),
 ("small-32",fixture(32,"src",0),None),
 ("collapsed-8192",fixture(8192,"src",64),Some(HashSet::from(["src".to_string()]))),
 ];
 let mut reverse=fixture(8192,"src",0);reverse.reverse();cases.push(("reverse",reverse,None));
 let mut late=fixture(8192,"src",0);late.swap(8190,8191);cases.push(("late-disorder",late,None));
 let multi=(0..8192).map(|i|InspectorFile{path:format!("group-{:04}/file-{i:08}",i/128),status:"modified".into(),lines:Some((1,2))}).collect();cases.push(("multi-root",multi,None));
 for(name,files,closed) in cases{
   let picked=files.get(20).map(|f|f.path.as_str());
   let(a,sa)=old::phase(&files,closed.as_ref(),picked);let(b,sb)=new::phase(&files,closed.as_ref(),picked);
   assert_eq!(sa,sb);assert_eq!(serde_json::to_vec(&a).unwrap(),serde_json::to_vec(&b).unwrap(),"{name}");
   drop((a,b));
   let loops=(32768/files.len()).clamp(3,512);
   paired(&format!("{name}-typed"),loops,||{black_box(old::phase(black_box(&files),closed.as_ref(),picked));},||{black_box(new::phase(black_box(&files),closed.as_ref(),picked));});
   if matches!(name,"shared-8192"|"branch-8192"|"late-disorder"|"collapsed-8192"|"small-32"){
      let values=as_legacy(&files);let(a,sa)=old::legacy(&values,closed.as_ref(),picked);let(b,sb)=new::legacy(&values,closed.as_ref(),picked);assert_eq!(sa,sb);assert_eq!(serde_json::to_vec(&a).unwrap(),serde_json::to_vec(&b).unwrap(),"{name} legacy");drop((a,b));
      paired(&format!("{name}-legacy"),loops,||{black_box(old::legacy(black_box(&values),closed.as_ref(),picked));},||{black_box(new::legacy(black_box(&values),closed.as_ref(),picked));});
   }
 }
}
