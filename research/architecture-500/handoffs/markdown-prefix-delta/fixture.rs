fn main() {
 use std::fs::File;
 use std::io::{BufWriter,Write};
 let args:Vec<String>=std::env::args().collect();
 let scenario=&args[1];let n=args[2].parse::<usize>().unwrap();let steps=args[3].parse::<u64>().unwrap();
 let mut text=String::new();
 for i in 0..n {
   match scenario.as_str() {
      "mixed"|"sibling"|"reference" => {
        text.push_str(&format!("## Result {i}\n\n{} **verified**.\n\n", "A measured result подтверждает вывод. ".repeat(32)));
        if i%4==0{ text.push_str(&format!("```rust\nlet value = {i};\n```\n\n")); }
        if scenario=="reference" {text.push_str("[local evidence][late]\n\n");}
      },
      "plain"=>text.push_str("Measured result confirms the important condition. "),
      "single"=>text.push_str("One plain result. "),
      _=>panic!("scenario")
   }
 }
 if scenario!="plain" && scenario!="single" { text.push_str("Final response in progress. "); }
 let mut doc=render::Document::default();let mut old_root:Option<Value>=None;
 let mut full_sum=0usize;let mut delta_sum=0usize;
 let mut wire_file=BufWriter::new(File::create(&args[4]).unwrap());
 let mut input=Arc::new(Content{language:"text/markdown".into(),source:text.clone(),context:serde_json::json!({"languages":["rust"]}),source_revision:Some(0)});
 for rev in 0..=steps {
   if rev>0 && !(scenario=="sibling"&&rev%4==0){
     if scenario=="reference" && rev==steps {text.push_str("\n\n[late]: https://example.org/verified\n");}
     else{text.push_str(&format!(" Verified update {rev:04} with evidence."));}
     input=Arc::new(Content{language:"text/markdown".into(),source:text.clone(),context:serde_json::json!({"languages":["rust"]}),source_revision:Some(rev)});
   }
   let root=doc.render_shared(&input).unwrap();
   let owners=render::fixture_child_owners(&doc);
   let bytes=serde_json::to_vec(&root).unwrap();
   let value:Value=serde_json::from_slice(&bytes).unwrap();
   assert_eq!(serde_json::to_vec(&value).unwrap(),bytes);
   let children=value["children"].as_array().unwrap();
   assert_eq!(children.len(),owners.len());
   let keep=old_root.as_ref().and_then(|v|v["children"].as_array()).map_or(0,|old|old.iter().zip(children).take_while(|(a,b)|serde_json::to_vec(a).unwrap()==serde_json::to_vec(b).unwrap()).count());
   for (child,owner) in children.iter().zip(&owners){assert_eq!(child,owner.as_ref());}
   let mut delta_len=bytes.len(); let mut fallback=true;
   if let Some(old)=old_root.as_ref() {
     // Plain replacement is always the conservative fallback. Check exact output parity.
     let old_children=old["children"].as_array().unwrap();
     let mut rebuilt=old.clone();
     rebuilt["children"]=Value::Array(old_children[..keep].iter().chain(&children[keep..]).cloned().collect());
     assert_eq!(serde_json::to_vec(&rebuilt).unwrap(),bytes);
     let delta=serde_json::json!({"base_revision":rev-1,"revision":rev,"keep_children":keep,"children":&children[keep..]});
     let d=serde_json::to_vec(&delta).unwrap();
     if d.len()<bytes.len(){delta_len=d.len();fallback=false;}
   }
   full_sum+=bytes.len();delta_sum+=delta_len;
   writeln!(wire_file,"{}",String::from_utf8(bytes.clone()).unwrap()).unwrap();
   println!("rev={rev} source={} children={} keep={keep} full={} candidate={delta_len} fallback={fallback}",text.len(),children.len(),bytes.len());
   old_root=Some(value);drop(owners);
 }
 println!("summary scenario={scenario} n={n} steps={steps} full={full_sum} candidate={delta_sum}");
}
