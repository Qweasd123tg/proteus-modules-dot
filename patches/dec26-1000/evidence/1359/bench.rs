#![allow(dead_code)]
mod remote;
#[path="old/draft.rs"]mod draft;
#[cfg(candidate)]#[path="new/submission.rs"]mod submission;
#[cfg(not(candidate))]#[path="old/submission.rs"]mod submission;
use std::{hint::black_box,time::Instant,sync::Arc};
fn source(mode:&str)->(String,usize){match mode{
"short"=>("Simple retained draft".into(),1_000_000),
"short-empty"=>(" ".into(),1_000_000),
"normal-32k"=>("Normal tool explanation with words. ".repeat(900),400_000),
"large-leading"=>(" \u{3000}\r\n".repeat(200_000)+"Нужная строка 🦀",100),
"large-trailing"=>("короткий заголовок with emoji 🦀\n".to_owned()+&"\u{3000}".repeat(300_000),100),
"large-blank"=>(" \u{3000}\r\n".repeat(200_000),100),
"width-4096"=>("x".repeat(4096),1_000_000),
_=>panic!()}}
fn cold(mode:&str,draws:usize){let text=if mode=="cold-short"{"Normal retained title".to_owned()}else{" ".to_owned()};let mut sum=0;let mut elapsed=0;for _ in 0..100 {let mut d=submission::Submissions::default();let mut editor=draft::Draft::default();let mut file=None;for _ in 0..1024{d.begin_edit(&text);d.finish_edit(false,&mut editor,&mut file);}let t=Instant::now();for _ in 0..draws{sum+=black_box(&d).drafts().map(|(_,label)|black_box(label.len())).sum::<usize>();}elapsed+=t.elapsed().as_nanos();black_box(d);}println!("{mode}-{draws} {:.3} {sum} {}",elapsed as f64/(1024*100*draws) as f64,std::mem::size_of::<submission::Submissions>());}
fn main(){let mode=std::env::args().nth(1).unwrap();if mode.starts_with("cold-"){cold(&mode,std::env::args().nth(2).unwrap().parse().unwrap());return;}let (text,iters)=source(&mode);let mut d=submission::Submissions::default();let mut editor=draft::Draft::default();let mut file=Some(Arc::new(remote::Upload{name:"Attachment file.txt".into(),bytes:vec![1]}));d.begin_edit("Earlier draft");d.finish_edit(false,&mut editor,&mut file);let id=d.drafts().next().unwrap().0;editor.paste(text);d.restore(id,&mut editor,&mut file);let initial=d.drafts().next().unwrap().1.to_owned();let start=Instant::now();let mut sum=0;for _ in 0..iters{let v=black_box(&d).drafts().next().unwrap().1;sum+=black_box(v.len());}let elapsed=start.elapsed().as_nanos();assert_eq!(sum,initial.len()*iters);println!("{mode} {:.3} {sum} {}",elapsed as f64/iters as f64,std::mem::size_of::<submission::Submissions>());}
