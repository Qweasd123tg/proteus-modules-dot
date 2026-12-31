fn audit_direct(){
 fn rng(x:&mut u64)->usize{*x^=*x<<13;*x^=*x>>7;*x^=*x<<17;*x as usize}
 let mut seed=0x900b630aa73ded0fu64;
 let atoms=["result","\u{00a0}","Café","中文","данные","ﬁ","ΣΟΣ","\u{0085}","\u{2028}","\u{2029}","\u{202e}","\u{200b}","\u{feff}","\u{200d}","emoji 🧪","- + = ^ ; : ? ! ( ) , .","www separated","WWW","https:example.com","https://example.com","x@example.org","www.example.org","&amp;","<tag>","*bold*","[ref]","`code`","x\\y","literal_underscore","quotes \"x\"","\t","\u{7f}","\u{0000}","http:foo","www．example"];
 let formulas=["x^2","E=mc^2","\\alpha + \\beta","\\frac{1}{2}","x\u{00a0}y","x\u{2028}y","x\u{0085}y","x\u{200b}y","x\u{202e}y","x\u{feff}y","中文+🧪","x—y·z","ΣΟΣ + β","x/y","a\\b","x\\_y","a_b","x\\$y","x $ y","x\\[y","x<y","x & y","x*y","$$x$$","x\n y"," x ","x\u{00a0}","x\r",""];
 let mut admitted=0;let mut declined=0;let mut exact=0;let mut admitted_bytes=0usize;
 for i in 0..2400{
  let good=i%3!=0;
  let mut paragraphs=Vec::new();let n=2+rng(&mut seed)%5;
  for j in 0..n{
   let mut line=format!("Explanation {i} section {j} {}", "known content подтверждает вывод ".repeat(12+rng(&mut seed)%20));
   for k in 0..(2+rng(&mut seed)%5){
    let atom=atoms[rng(&mut seed)%if good{19}else{atoms.len()}];line.push_str(atom);line.push(' ');
    if j==0||k%2==0 {let formula=formulas[rng(&mut seed)%if good{14}else{formulas.len()}];line.push('$');line.push_str(formula);line.push('$');line.push_str([" ",". ","! ","? ",", ","; ",": "][rng(&mut seed)%7]);}
   }
   if !good&&i%7==0{line.push('$');}
   if !good&&i%11==0{line.push_str("\nSoft wrap.");}
   if !good&&i%13==0{line.push_str("  ");}
   else{line.push_str("conclusion.");}
   paragraphs.push(line);
  }
  let separator="\n".repeat(2+rng(&mut seed)%5);
  let source=paragraphs.join(&separator)+&"\n".repeat(rng(&mut seed)%5);
  let is_admitted=inlines::audit_admitted(&source);if is_admitted{admitted+=1;admitted_bytes+=source.len()}else{declined+=1}
  let styled=i%2==0;
  let after=inlines::render("same",&source,Some("latex"),styled).map(|r|r.map(|v|serde_json::to_vec(&*v).unwrap()));
  let before=inlines_before::render("same",&source,Some("latex"),styled).map(|r|r.map(|v|serde_json::to_vec(&*v).unwrap()));
  match (before,after){(Ok(a),Ok(b))=>{if a!=b{std::fs::write("/tmp/math-proof-mismatch.md",&source).unwrap();std::fs::write("/tmp/math-proof-before.json",a.unwrap_or_default()).unwrap();std::fs::write("/tmp/math-proof-after.json",b.unwrap_or_default()).unwrap();panic!("different i={i} admitted={is_admitted}")}exact+=1;},(Err(a),Err(b))=>{assert_eq!(a.to_string(),b.to_string());exact+=1;},_=>panic!("different error i={i} admitted={is_admitted}")}
 }
 println!("cases={exact} literal_proof_admitted={admitted} declined={declined} admitted_source_bytes={admitted_bytes}");
}
fn main(){
 let mut total=0usize;let mut bytes=0usize;
 for trial in 0..24{
  let base=(0..(10+trial%5)).map(|i|format!("Explanation {trial} part {i} {} Formula ${}$ verified.","data confirms result подтверждение ".repeat(14+i%4),if i%2==0 {"x^2"}else{r"\frac{1}{2}"})).collect::<Vec<_>>().join("\n\n");
  let mut source=base.clone();let mut langs=vec!["latex","rust"];
  let mut newer=render::Document::default();let mut older=render_before::Document::default();
  let input=|source:&str,langs:&[&str],rev|Arc::new(Content{language:"text/markdown".into(),source:source.to_owned(),context:proteus_extension::json!({"languages":langs}),source_revision:Some(rev)});
  let mut current=input(&source,&langs,0);
  for rev in 0..=12{
   match rev {
    0|3|10=>{},
    1=>{source.push_str("\n\nFurther result $z$." );current=input(&source,&langs,rev);},
    2=>{source.push_str(" Another complete $a+b$." );current=input(&source,&langs,rev);},
    4=>{source.push_str("\n\nUnofficial price $100 or unmatched $" );current=input(&source,&langs,rev);},
    5=>{source.push_str("x$." );current=input(&source,&langs,rev);},
    6=>{source=source.replace("Formula $x^2$", "Formula $v^3$");current=input(&source,&langs,rev);},
    7=>{langs=vec!["tex","rust"];current=input(&source,&langs,rev);},
    8=>{source.push_str("\n\n```rust\nlet result = 1;\n```\n\nMore **rich** text [ref][later] $b$." );current=input(&source,&langs,rev);},
    9=>{source.push_str("\n\n[later]: /evidence\n" );current=input(&source,&langs,rev);},
    11=>{langs=vec!["rust"];current=input(&source,&langs,rev);},
    12=>{source=base.clone();langs=vec!["latex","rust"];current=input(&source,&langs,rev);},
    _=>unreachable!()
   }
   let a=serde_json::to_vec(&older.render_shared(&current).unwrap()).unwrap();let b=serde_json::to_vec(&newer.render_shared(&current).unwrap()).unwrap();
   if a!=b {std::fs::write("/tmp/math-warm-mismatch.md",&source).unwrap();std::fs::write("/tmp/math-warm-before.json",&a).unwrap();std::fs::write("/tmp/math-warm-after.json",&b).unwrap();panic!("full Document mismatch trial={trial} rev={rev}")}
   total+=1;bytes+=a.len();
 }
 }
 println!("actual Document warm histories=24 revisions_per_history=13 byte_exact_roots={total} wire_bytes_each={bytes}");
}
