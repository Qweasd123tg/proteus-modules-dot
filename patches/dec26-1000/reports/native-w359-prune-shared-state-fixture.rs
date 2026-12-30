use opentui::testing::TestApp;
use serde_json::json;
use opencode_tui::prompt::history::{History,Cursor};
use opencode_tui::prompt::editor::Shared;
use opencode_local::{jsonl,lock};
use std::{fs,path::Path,time::{Duration,SystemTime}};
fn age(p:&Path){fs::write(p,b"synthetic media").unwrap();fs::File::options().write(true).open(p).unwrap().set_modified(SystemTime::now()-Duration::from_secs(2*86400)).unwrap();}
fn setup(d:&Path){
 let m=d.join("prompt-media");fs::create_dir_all(&m).unwrap();
 for name in ["history.png","stash.png","expired.png"]{age(&m.join(name))}
 fs::write(m.join("fresh.png"),b"fresh").unwrap();
 fs::write(d.join("prompt-history.jsonl"),format!("{}\n",json!({"text":"history","pasted":[],"files":[{"uri": "file:///history.png","path":m.join("history.png") }]}))).unwrap();
 fs::write(d.join("prompt-stash.jsonl"),format!("{}\n",json!({"prompt":{"text":"stash","pasted":[],"files":[{"uri":"file:///stash.png","path":m.join("stash.png")}]},"timestamp":1}))).unwrap();
}
fn barrier(blocked:&str){
 let d=opencode_util::temp::tempdir().unwrap(); setup(d.path());
 let blocked_file=d.path().join(blocked);
 let lock=lock::acquire(&d.path().join("locks"),&blocked_file.to_string_lossy(),&Default::default()).unwrap();
 let app=TestApp::new(40,12);
 let shared=Shared::new(&app,Some(d.path().to_owned()));
 let history=&shared.history;
 let stash=&shared.stash;
 let old=||history.step(&Cursor::default(),-1,"",jsonl::empty_prompt);
 let stash_loaded=||stash.list().iter().any(|x|x["prompt"]["text"]=="stash");
 let history_loaded=||old().is_some_and(|x|x["text"]=="history");
 let wait=Duration::from_secs(15);
 let m=d.path().join("prompt-media");
 if blocked=="prompt-stash.jsonl"{
  assert!(app.wait_until(wait,history_loaded));
  assert!(!stash_loaded());
 }else{
  assert!(app.wait_until(wait,stash_loaded));
  assert!(!history_loaded());
 }
 // First publication while another loader's real file lock is held must not prune.
 assert!(m.join("expired.png").exists());
 // The original in-memory append semantics and ordered worker write remain unchanged.
 history.append(&app,json!({"text":"early","pasted":[]}),String::new());
 assert_eq!(old().unwrap()["text"],"early");
 lock.release().unwrap();
 assert!(app.wait_until(wait,||stash_loaded()&&!m.join("expired.png").exists()&&fs::read_to_string(d.path().join("prompt-history.jsonl")).is_ok_and(|s|s.contains("\"early\""))));
 let cursor=Cursor::default();
 assert_eq!(history.step(&cursor,-1,"",jsonl::empty_prompt).unwrap()["text"],"early");
 assert_eq!(history.step(&cursor,-1,"early",jsonl::empty_prompt).unwrap()["text"],"history");
 for name in ["history.png","stash.png","fresh.png"]{assert!(m.join(name).exists(),"{name}")}
}
#[test]fn history_first_while_stash_locked(){barrier("prompt-stash.jsonl")}
#[test]fn stash_first_while_history_locked(){barrier("prompt-history.jsonl")}
#[test]fn standalone_load_still_prunes(){
 let d=opencode_util::temp::tempdir().unwrap();setup(d.path());let app=TestApp::new(40,12);
 let history=History::load(&app,Some(d.path().to_owned()));
 let m=d.path().join("prompt-media");
 assert!(app.wait_until(Duration::from_secs(15),||history.step(&Cursor::default(),-1,"",jsonl::empty_prompt).is_some()));
 assert!(!m.join("expired.png").exists());assert!(m.join("stash.png").exists());
}
