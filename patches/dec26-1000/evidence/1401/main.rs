#![allow(dead_code)]
#[path="parser/lib.rs"] mod diff;
#[path="new/src/ui/diff/prefix.rs"] mod prefix;
use diff::{File,FileInfo};
use std::{sync::Arc,hint::black_box,time::Instant};
fn old(text:&Arc<String>, info:&[FileInfo])->Vec<Arc<File>>{
 diff::parse_shared(text,info).into_iter().map(Arc::new).collect()
}
fn new(previous_text:&Arc<String>,text:&Arc<String>,prev:&[Arc<File>],old_info:&[FileInfo],info:&[FileInfo])->Vec<Arc<File>>{
 if let Some(mut p)=prefix::reuse(previous_text,text,prev,old_info,info){p.files.extend(diff::parse(&text[p.bytes..], &p.info).into_iter().map(Arc::new));p.files}else{old(text,info)}
}
fn retain_unchanged_files(
    previous: &[Arc<File>],
    files: &mut [Arc<File>],
    indices: &mut [Option<usize>],
    width_known: impl Fn(usize) -> bool,
    syntax_ready: impl Fn(usize) -> bool,
) -> Vec<Option<usize>> {
    debug_assert_eq!(files.len(), indices.len());
    files
        .iter_mut()
        .zip(indices)
        .map(|(file, index)| {
            let i = (*index)?;
            let old = &previous[i];
            if Arc::ptr_eq(old, file)
                || (old.patch.as_str().len() == file.patch.as_str().len() && old == file)
            {
                // A retained row or Copy button may still own this parsed file.
                *file = Arc::clone(old);
                return Some(i);
            }
            // An in-flight syntax task holds a weak reference to the old
            // file, so only a completed result can outlive a replacement.
            // Equal raw blocks preserve line kinds and hunk separators;
            // the syntax sides also depend on the old and new paths.
            if !(syntax_ready(i)
                && old.path == file.path
                && old.old_path == file.old_path
                && old.lines.len() == file.lines.len()
                && !old.patch.is_empty()
                && old.patch == file.patch)
            {
                *index = None;
            }
            (width_known(i)
                && old.lines.len() == file.lines.len()
                && old.lines.iter().zip(&file.lines).all(|(before, after)| {
                    before.no_newline == after.no_newline && before.text == after.text
                }))
            .then_some(i)
        })
        .collect()
}


fn retain(prev:&[Arc<File>],mut files:Vec<Arc<File>>)->Vec<Arc<File>>{
 let mut paths=std::collections::HashMap::with_capacity(prev.len());
 for (i,f) in prev.iter().enumerate(){paths.entry(f.path.as_str()).or_insert(i);}
 let mut indices=files.iter().map(|f|paths.get(f.path.as_str()).copied()).collect::<Vec<_>>();
 black_box(retain_unchanged_files(prev,&mut files,&mut indices, |_| true, |_| true));
 files
}
fn status(name:&str)->u64{
 let s=std::fs::read_to_string("/proc/self/status").unwrap();
 s.lines().find_map(|l|l.strip_prefix(name)).unwrap().split_whitespace().next().unwrap().parse().unwrap()
}
fn file(path:&str, rows:usize, value:u32)->String{
 let mut s=format!("diff --git a/{path} b/{path}\nindex 0000000..1111111 100644\n--- a/{path}\n+++ b/{path}\n@@ -1,{rows} +1,{rows} @@\n");
 for i in 0..rows {s.push_str(&format!("-fn old_{i}() {{ println!(\"previous {i} {value}\"); }}\n+fn new_{i}() {{ println!(\"changed {i} {value}\"); }}\n"))}
 s
}
fn info(path:&str,status:&str,msg:Option<&str>)->FileInfo{FileInfo{path:path.into(),status:status.into(),message:msg.map(str::to_owned)}}
fn corpus(){
 let a=file("src/a.rs",2500,0);
 let cases=vec![
 file("src/a.rs",6,1),
 file("src/b.rs",5,2),
 "diff --git a/src/a.rs b/src/a.rs\nBinary files a/src/a.rs and b/src/a.rs differ\n".into(),
 "diff --git a/src/a.rs b/src/renamed.rs\nsimilarity index 100%\nrename from src/a.rs\nrename to src/renamed.rs\n".into(),
 "diff --git a/abc b/abc\nGIT binary patch\nliteral 1\nA00000\n\n".into(),
 "diff --git a/foo b/foo\n@@ -2,1 +2,1 @@\n-old\n+new\n\\ No newline at end of file\n".into(),
 "diff --git a/foo b/foo\n@@ -2,4 +2,4 @@\n-old\n+new".into(),
 "diff --git a/foo b/foo\r\n@@ -2,1 +2,1 @@\r\n-старое\r\n+новое\r\n".into(),
 "diff --git a/foo b/foo\n@@ -2,1 +2,1 @@\n-old\n*** End of File\n+new\n".into(),
 "--- old\n+++ new\n@@ -1 +1 @@\n-a\n+b\n".into(),
 "*** Begin Patch\n*** Update File: x\n+new\n*** End Patch\n".into(),
 "diff --git a/foo b/foo\n@@ -1 +1 @@\n-old\n+new\n--- x\n+++ y\n@@ -1 +1 @@\n-old\n+new\n".into(),
 "diff --git a/foo b/foo\n@@ -1 +1 @@\n-old\n+new\n--- x\n*** End Patch\n+++ y\n@@ -1 +1 @@\n-old\n+new\n".into(),
 "diff --git a/foo b/foo\n--- /dev/null\n+++ /dev/null\n".into(),
 String::new(),
 ];
 let sets=[vec![],vec![info("src/a.rs","modified",None),info("foo","added",None)],vec![info("src/a.rs","renamed",Some("hello")),info("foo","deleted",None)],vec![info("foo","added",None),info("src/a.rs","modified",None),info("src/a.rs","",Some("dup")),info("missing","added",Some("note"))],vec![info("missing","",Some("pending"))]];
 let mut total=0;let mut reuse_count=0;
 for x in &cases {for y in &cases {for (i,oi) in sets.iter().enumerate(){for (j,ni) in sets.iter().enumerate(){
    // Large real comparable prefix and tails; vary whether a marker was omitted,
    // whether old/new split at line start, metadata conflicts/duplicate paths.
    let (s,t)=(Arc::new(format!("{a}{x}")),Arc::new(format!("{a}{y}")));
    let prev=old(&s,oi);
    let want=old(&t,ni);let got=new(&s,&t,&prev,oi,ni);
    assert_eq!(want,got,"case {x:?} {y:?} metadata {i} {j}");
    reuse_count+=usize::from(got.first().zip(prev.first()).is_some_and(|(a,b)|Arc::ptr_eq(a,b)));
    total+=1;
 }}}}
 // Old clipboard compaction certificate: marker absent in new raw block.
 let marked=Arc::new(a.replacen("-fn old_0","*** End of File\n-fn old_0",1));
 let unmarked=Arc::new(a.clone());let p=old(&marked,&[]);
 assert!(prefix::reuse(&marked,&unmarked,&p,&[],&[]).is_none());
 // Raw source containing EOF-midline, malformed Git boundary, metadata sentinel.
 for tail in ["", "diff --git broken", "\n", "*** End Patch\n", "--- x\n+++ y\n", "diff --git a/new b/new\n"]{
   let s=Arc::new(format!("{a}{tail}"));let t=Arc::new(format!("{a}diff --git a/c b/c\n"));let p=old(&s,&[]);assert_eq!(old(&t,&[]),new(&s,&t,&p,&[],&[]));total+=1;
 }
 println!("parity={total} reuse={reuse_count}");
}
fn cpu()->u64{let s=rustix::time::clock_gettime(rustix::time::ClockId::ThreadCPUTime);s.tv_sec as u64*1_000_000_000+s.tv_nsec as u64}
fn bench(n:usize,rows:usize,mode:&str){
 let first=(0..n).map(|i|file(&format!("src/file{i}.rs"),rows,0)).collect::<String>();
 let text=Arc::new(first);
 let next=Arc::new(match mode{"append"=>format!("{}{}",text,file("src/next.rs",rows,1)),"changed"=>text.replacen("previous 0 0","previous 0 9",1),"mixed"=>text.replacen("diff --git ","*** Update File: ",1),_=>unreachable!()});
 let oi=(0..n).map(|i|info(&format!("src/file{i}.rs"),"modified",None)).chain(std::iter::once(info("src/next.rs","modified",Some("loading")))).collect::<Vec<_>>();
 let ni=(0..n).map(|i|info(&format!("src/file{i}.rs"),"modified",None)).chain(std::iter::once(info("src/next.rs","modified",None))).collect::<Vec<_>>();
 let p=old(&text,&oi);let expected=old(&next,&ni);let got=new(&text,&next,&p,&oi,&ni);assert_eq!(expected,got);assert_eq!(retain(&p,expected.clone()),retain(&p,got.clone()));
 let reused=got.iter().filter(|f|p.iter().any(|old|Arc::ptr_eq(f,old))).count();
 let reps=(15_000_000/next.len()).clamp(8,5000);
 let run=|b:bool|{let c=cpu();let t=Instant::now();for _ in 0..reps{let result=if b{new(black_box(&text),black_box(&next),black_box(&p),black_box(&oi),black_box(&ni))}else{old(black_box(&next),black_box(&ni))};black_box(retain(&p,result));}let wall=t.elapsed().as_nanos()as f64/reps as f64/1000.;let cpu=(cpu()-c)as f64/reps as f64/1000.;(wall,cpu)};
 println!("n={n} rows={rows} mode={mode} input={} next={} reuse={reused} reps={reps}",text.len(),next.len());
 for _ in 0..7{let a=run(false);let aa=run(false);let b=run(true);let z=run(false);println!("wall {:.3}/{:.3}/{:.3}/{:.3} ratios AA={:.3} B={:.3}; CPU {:.3}/{:.3}/{:.3}/{:.3} ratios AA={:.3} B={:.3}",a.0,aa.0,b.0,z.0,aa.0/((a.0+z.0)/2.),b.0/((a.0+z.0)/2.),a.1,aa.1,b.1,z.1,aa.1/((a.1+z.1)/2.),b.1/((a.1+z.1)/2.));}
}

fn peak(new_mode:bool,n:usize,rows:usize) {
 let text=Arc::new((0..n).map(|i|file(&format!("src/file{i}.rs"),rows,0)).collect::<String>());
 let next=Arc::new(format!("{}{}",text,file("src/next.rs",rows,1)));
 let oi=(0..n).map(|i|info(&format!("src/file{i}.rs"),"modified",None)).chain(std::iter::once(info("src/next.rs","modified",Some("loading")))).collect::<Vec<_>>();
 let ni=(0..n).map(|i|info(&format!("src/file{i}.rs"),"modified",None)).chain(std::iter::once(info("src/next.rs","modified",None))).collect::<Vec<_>>();
 let p=old(&text,&oi);
 let before=(status("VmHWM:"),status("VmRSS:"));
 let prepared=if new_mode{new(&text,&next,&p,&oi,&ni)}else{old(&next,&ni)};
 let during=(status("VmHWM:"),status("VmRSS:"));
 let result=retain(&p,prepared);
 let after=(status("VmHWM:"),status("VmRSS:"));
 black_box((&result,&p,&text,&next));
 println!("new={new_mode} bytes={} before={before:?} during={during:?} after={after:?}",next.len());
}
fn main(){let args:Vec<_>=std::env::args().collect();if args.len()==1{corpus()}else if args[1]=="peak"{peak(args[2]=="new",args[3].parse().unwrap(),args[4].parse().unwrap())}else{bench(args[1].parse().unwrap(),args[2].parse().unwrap(),&args[3])}}
