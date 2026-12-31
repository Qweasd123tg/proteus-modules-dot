#![allow(dead_code)]
mod old;mod new;
use std::hint::black_box;
fn main(){
 let old_branch=std::env::args().nth(1).as_deref()==Some("old");
 let child=r#"<rect x="2" y="4" width="30" height="20" fill="gray"/>"#;
 let source=format!("<svg width=\"100%\" height=\"100%\">{}</svg>",child.repeat(4600));
 for _ in 0..20{
   let(w,h)=if old_branch{old::dimensions(black_box(&source))}else{new::dimensions(black_box(&source))};
   black_box(proteus_extension::ui::svg(&source,w,h));
 }
 let smaps=std::fs::read_to_string("/proc/self/smaps_rollup").unwrap();
 let status=std::fs::read_to_string("/proc/self/status").unwrap();
 println!("{} bytes",source.len());
 for line in status.lines().filter(|l|l.starts_with("VmHWM:")||l.starts_with("VmRSS:")){println!("{line}")}
 for line in smaps.lines().filter(|l|l.starts_with("Pss_Anon:")||l.starts_with("Pss:")){println!("{line}")}
}
