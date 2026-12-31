#![allow(dead_code)]
mod old;mod new;
use std::{hint::black_box,time::Instant};
use proteus_extension::{Value,ui};
fn projected(s:&str,old_branch:bool)->Value{
 let (w,h)=if old_branch {old::dimensions(s)}else{new::dimensions(s)};
 ui::svg(s,w,h)
}
fn main(){
 let child=r##"<rect x="2" y="4" width="30" height="20" fill="#808080"/>"##;
 let child=child.replace("#808080","gray");
 let paths=child.repeat(4200);
 let malformed=child.repeat(4200)+"<wrong";
 let variants=[
 ("percentage",r#"<svg width="100%" height="100%">"#,paths.as_str(),"</svg>"),
 ("auto",r#"<svg width="auto" height="auto">"#,paths.as_str(),"</svg>"),
 ("invalid-box",r#"<svg viewBox="0 0 -1 20">"#,paths.as_str(),"</svg>"),
 ("partial-percentage",r#"<svg width="480" height="50%">"#,paths.as_str(),"</svg>"),
 ("malformed-tail",r#"<svg width="100%" height="100%">"#,malformed.as_str(),"</svg>"),
 ("real-nondefault",r#"<svg viewBox="0 0 1000 250">"#,paths.as_str(),"</svg>"),
 ("valid-viewbox",r#"<svg width="100%" height="30" viewBox="0 0 20 10">"#,paths.as_str(),"</svg>"),
 ("default-sized",r#"<svg width="640" height="360">"#,paths.as_str(),"</svg>"),
 ("no-viewport",r#"<svg class="container">"#,paths.as_str(),"</svg>"),
 ("namespaced",r#"<svg xmlns:vp="urn:test" vp:width="300" height="120">"#,paths.as_str(),"</svg>"),
 ("entity",r#"<svg width="&#54;40" height="360">"#,paths.as_str(),"</svg>"),
 ("small-percent",r#"<svg width="100%" height="100%">"#,child.as_str(),"</svg>"),
 ];
 for (name,header,body,tail) in variants {
   let source=format!("{header}{body}{tail}");
   assert_eq!(projected(&source,true),projected(&source,false),"{name}");
   let loops=(8*1024*1024/source.len()).clamp(3,3000);
   for pair in 0..9{
     let mut out=[0.;2];
     for j in 0..2{
       let old_branch=(pair+j)%2==0;let start=Instant::now();
       for _ in 0..loops{black_box(projected(black_box(&source),old_branch));}
       out[!old_branch as usize]=start.elapsed().as_nanos()as f64/loops as f64;
     }
     println!("{name} {} {pair} {:.2} {:.2}",source.len(),out[0],out[1]);
   }
 }
}
