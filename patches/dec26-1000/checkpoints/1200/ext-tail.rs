fn main(){
 use std::{hint::black_box,time::Instant,hash::{Hash,Hasher}};
 let a:Vec<String>=std::env::args().collect();let k=&a[1];let reps:usize=a[2].parse().unwrap();
 let source=match k.as_str(){
 "code"=>format!("```rust\n{}", "let sample = \"```\"; let n = 42;\n".repeat(2000)),
 "table"=>format!("| Module | Value | Status |\n| :--- | ---: | :---: |\n{}", "| Measured node | 32.5 | Проверено |\n".repeat(1500)),
 "nested"=>(0..900).map(|i| format!("{}- Keep *the current catalog*, compare **the saved baseline** with `records.rs`.",if i%3==0{""}else{"  "})).collect::<Vec<_>>().join("\n"),
 "math"=>(0..4).map(|_|format!("Compute ${}$ and record result.", "x+y=2".repeat(2000))).collect::<Vec<_>>().join(" "),
 "epilogue"=>format!("> Summary of **prior measurements**.\n\n{}", vec!["Record the measured result and check the current baseline. ".repeat(22);192].iter().map(|s|s.trim_end()).collect::<Vec<_>>().join("\n\n")),
 "ordinary"=>"A typical short answer with an ordinary sentence.".to_string(),_=>unreachable!()};
 let context=if k=="math"{proteus_extension::json!({"languages":["latex"]})}else{Value::Null};
 let input=Arc::new(Content{language:"text/markdown".into(),source,context,source_revision:None});
 let render=||{let mut doc=render::Document::default();doc.render_shared(&input).unwrap()};
 let mut h=std::collections::hash_map::DefaultHasher::new();serde_json::to_vec(&render()).unwrap().hash(&mut h);let digest=h.finish();
 let t=Instant::now();for _ in 0..reps{black_box(render());}
 println!("{} {} {}",input.source.len(),digest,t.elapsed().as_nanos()/reps as u128);
}
