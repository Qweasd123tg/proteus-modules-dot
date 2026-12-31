#![allow(dead_code)]
mod escape;
mod old;
mod new;
use std::{hint::black_box,time::Instant};
fn render(source: &str)->proteus_extension::Result<String>{
    Ok(markdown::to_html_with_options(source,&markdown::Options::gfm()).expect("gfm"))
}
fn fixture(n:usize,field: &str,late:bool, open_left:bool)->String {
 let mut src=if open_left {"Service | Guide | Count\n--- | :--: | ---:\n".to_string()}else{"| Service | Guide | Count |\n|---|:--:|---:|\n".to_string()};
 for i in 0..n {
   let field=if late && i+1!=n {"Verified report"}else{field};
   if open_left {src.push_str(&format!("Service record {i} | {field} | 123\n"));} else {src.push_str(&format!("| Service record {i} | {field} | 123 |\n"));}
 }
 src
}
fn main(){
 let long_ascii=format!("[{}](/logs/{})","Long trace report ".repeat(24).trim_end(),"identifier-".repeat(32));
 let long_unicode=format!("[{}](/logs/{})","новый отчёт ".repeat(24).trim_end(),"identifier-".repeat(32));
 let literals="Verified service record and monthly estimate";
 let cases=[
 ("dense-2k",fixture(2000,"[guide-name](https://example.test:8080/api/v1?key=abc#now)",false,false)),
 ("long-ascii-2k",fixture(2000,&long_ascii,false,false)),
 ("long-unicode-2k",fixture(2000,&long_unicode,false,true)),
 ("ordinary-2k",fixture(2000,literals,false,false)),
 ("formatted-2k",fixture(2000,"**verified-report**",false,false)),
 ("late-link-2k",fixture(2000,"[guide](/logs/1)",true,false)),
 ("mixed-unsupported",fixture(500,"[guide](https://example.test?a=1&b=2)",false,false)),
 ("small-link-500",fixture(500,"[guide](/logs/1)",false,false)),
 ];
 for(name,source) in cases {
  let expected=old::Table::parse(&source).unwrap().compile(render).unwrap().unwrap();
  let actual=new::Table::parse(&source).unwrap().compile(render).unwrap().unwrap();
  assert_eq!(actual,expected,"{name}");
  assert_eq!(actual,render(&source).unwrap(),"gfm {name}");
  let loops=(2*1024*1024/source.len()).clamp(3,50);
  for pair in 0..9 {
   let mut t=[0.;2];
   for j in 0..2{
    let old_branch=(pair+j)%2==0;
    let start=Instant::now();
    for _ in 0..loops {
      let result=if old_branch {old::Table::parse(black_box(&source)).unwrap().compile(render)} else {new::Table::parse(black_box(&source)).unwrap().compile(render)};
      black_box(result.unwrap().unwrap());
    }
    t[usize::from(!old_branch)]=start.elapsed().as_nanos() as f64/loops as f64;
   }
   println!("{name} {} {pair} {:.2} {:.2}",source.len(),t[0],t[1]);
  }
 }
}
