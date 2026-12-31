mod inline_list;
mod graph;
mod before;
mod history_data;
use proteus_extension::{json,Value};
use std::hint::black_box;
fn page(kind:&str,n:usize,offset:usize)->Value{
 let entries=(0..n).map(|idx|{let i=offset+idx;let owner=match kind{"same"=>0,"alt"=>i%2,"eight"=>i%8,"runs"=>i/20,"unique"=>i,"empty"=>0,"mixed"=>if i%7==0{i}else{i%3},"collision"=>i%4,"missing"=>i%4,_=>panic!("kind")};
 let author=if kind=="collision"{["ab","a","αβ","α"][owner].into()}else if kind=="empty"{String::new()}else{format!("Author {owner:06} Иванов")};let email=if kind=="collision"{["c","bc","γ","βγ"][owner].into()}else if kind=="empty"{String::new()}else if owner%2==0{format!("{}+owner-{owner}@users.noreply.github.com",owner+1)}else{format!("person-{owner:06}@example.test")};json!({"author":if kind=="missing"&&owner%2==0{Value::Null}else{Value::String(author)},"email":if kind=="missing"&&owner%3==0{json!(7)}else{Value::String(email)},"hash":format!("{i:040x}"),"short":format!("{:07x}",i),"summary":format!("Commit message {idx} verified"),"parents":[format!("{:040x}",i+1)],"time":1800000000+i,"refs":[]})}).collect::<Vec<_>>();
 json!({"entries":entries,"has_more":true,"head":"0000000000000000000000000000000000000001"})
}
fn read_mem()->String{std::fs::read_to_string("/proc/self/smaps_rollup").unwrap().lines().filter(|s|s.starts_with("Pss_Anon:")||s.starts_with("Pss:")).collect::<Vec<_>>().join(" ")}
fn main(){let a:Vec<String>=std::env::args().collect();let mode=&a[1];let kind=&a[2];let graph=a[3]=="graph";let iterations=a[4].parse::<usize>().unwrap();let n=100;
 if mode=="benchbefore"||mode=="benchafter" {let v=page(kind,n,0);if mode=="benchbefore"{for _ in 0..iterations{black_box(before::Log::decode_page(black_box(&v),graph));}}else{for _ in 0..iterations{black_box(history_data::Log::decode_page(black_box(&v),graph));}}return;}
 if mode=="parity"{for p in 0..iterations{let v=page(kind,n,p*n);let old=before::Log::decode_page(&v,graph);let new=history_data::Log::decode_page(&v,graph);for (a,b) in old.entries.iter().zip(new.entries.iter()){
 assert_eq!((a.hash(),a.short(),a.summary(),a.author.as_ref(),a.email.as_ref(),a.github_user_id,a.time),(b.hash(),b.short(),b.summary(),b.author(),b.email(),b.github_user_id(),b.time));assert_eq!(a.parents.ids().collect::<Vec<_>>(),b.parents.ids().collect::<Vec<_>>());assert_eq!(a.parents.has_any(),b.parents.has_any());
 }}println!("parity {kind} {graph} {} rows",n*iterations);return}
 println!("size before={} after={} base {}",std::mem::size_of::<before::LogEntry>(),std::mem::size_of::<history_data::LogEntry>(),read_mem());let mut elapsed=std::time::Duration::ZERO;
 if mode=="before"{let mut rows=Vec::new();for p in 0..iterations{let v=page(kind,n,p*n);let start=std::time::Instant::now();let log=before::Log::decode_page(&v,graph);rows.extend(log.entries);elapsed+=start.elapsed();black_box(&rows);}println!("before {kind} graph={graph} rows={} us_per_page={:.3} memory {}",rows.len(),elapsed.as_secs_f64()*1e6/iterations as f64,read_mem());black_box(&rows);}else{let mut rows=Vec::new();for p in 0..iterations{let v=page(kind,n,p*n);let start=std::time::Instant::now();let log=history_data::Log::decode_page(&v,graph);rows.extend(log.entries);elapsed+=start.elapsed();black_box(&rows);}println!("after {kind} graph={graph} rows={} us_per_page={:.3} memory {}",rows.len(),elapsed.as_secs_f64()*1e6/iterations as f64,read_mem());black_box(&rows);}
}
