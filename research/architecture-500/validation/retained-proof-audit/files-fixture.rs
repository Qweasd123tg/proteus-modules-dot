fn main(){
 use std::collections::HashMap;
 fn rng(x:&mut u64)->usize{*x^=*x<<13;*x^=*x>>7;*x^=*x<<17;*x as usize}
 struct Loader{listings:HashMap<String,Rc<tree::Listing>>,pending:bool,reads:usize}
 impl tree::Loader for Loader{
  fn listing(&mut self,path:&str,_:Option<&Rc<tree::Listing>>)->Result<Rc<tree::Listing>>{self.reads+=1;if self.pending{return Err(proteus_extension::HttpPending.into())}self.listings.get(path).cloned().ok_or_else(||proteus_extension::anyhow!("not found {path}"))}
 }
 fn contents(root_version:usize)->HashMap<String,Rc<tree::Listing>>{
  let mut root_entries=Vec::new();for d in ["src","docs","vendor","other"]{root_entries.push(json!({"name":d,"path":d,"kind":"directory"}));}
  for i in 0..if root_version%5==4 {520}else{600}{let p=format!("file-{i:04}.rs");root_entries.push(json!({"name":p,"path":p,"kind":"file"}));}
  let folders=[("src",vec![json!({"name":"deep","path":"src/deep","kind":"directory"})]),("src/deep",vec![json!({"name":"alpha.rs","path":"src/deep/alpha.rs","kind":"file"})]),("docs",vec![json!({"name":"guide","path":"docs/guide","kind":"file"})]),("vendor",vec![json!({"name":"lib","path":"vendor/lib","kind":"directory"})]),("vendor/lib",vec![json!({"name":"b.rs","path":"vendor/lib/b.rs","kind":"file"})]),("other",Vec::new())];
  let mut map=HashMap::new();map.insert("".into(),Rc::new(tree::Listing::parse(&json!({"workspace_path":format!("/work/project-{root_version}"),"entries":root_entries,"truncated":root_version%7==6}))));
  for (p,entries) in folders {map.insert(p.into(),Rc::new(tree::Listing::parse(&json!({"entries":entries}))));}map
 }
 let mut a=Files::default();let mut b=Files::default();let mut h=Host::default();let mut seed=0x4dceab997baf4781u64;let mut version=0;
 let c=contents(version);let mut la=Loader{listings:c.clone(),pending:false,reads:0};let mut lb=Loader{listings:c,pending:false,reads:0};
 let mut ar=HashMap::new();let mut br=HashMap::new();let mut snapshots=0;let mut retained=0;let mut exact_bytes=0;let mut equal_skips=0;let mut equal_errors=0;let mut transitions=[0usize;14];
 for step in 0..1200{
  let choice=rng(&mut seed)%14;transitions[choice]+=1;let folder=["src/deep","src","docs","vendor/lib","vendor","other",""][rng(&mut seed)%7];
  let old_epoch=a.project.stable_layout().map(|x|x.0);
  match choice{
   0|1|2=>{h.active_document=Some(json!(format!("file-{:04}.rs",rng(&mut seed)%600)));},
   3=>{let path=["src/deep/alpha.rs","vendor/lib/b.rs","docs/guide"][rng(&mut seed)%3];h.active_document=Some(json!(path));a.project.reveal(path);b.project.reveal(path);},
   4=>{a.project.expand(folder,&mut la);b.project.expand(folder,&mut lb);},
   5=>{a.project.collapse(folder);b.project.collapse(folder);a.project.park_large_closed_listing(folder);b.project.park_large_closed_listing(folder);},
   6|7=>{
     let paths=["src/deep/alpha.rs","docs/guide","vendor/lib/b.rs","file-0001.rs","file-0500.rs","file-0599.rs","invalid//path","unknown/"];
     let statuses=["added","modified","deleted","conflict","unrecognized","renamed","untracked"];
     let entries=(0..(rng(&mut seed)%40)).map(|_|json!({"path":paths[rng(&mut seed)%paths.len()],"status":statuses[rng(&mut seed)%statuses.len()]})).collect::<Vec<_>>();
     let v=json!({"entries":entries,"repository":rng(&mut seed)%5!=0,"truncated":rng(&mut seed)%3==0}); a.git.apply_snapshot(&v);b.git=Git::default();b.git.apply_snapshot(&v);snapshots+=1;
   },
   8=>{a.reset_git();b.reset_git();},
   9=>{version+=1;let c=contents(version);la.listings=c.clone();lb.listings=c;let full=rng(&mut seed)%2==0;a.project.invalidate(full);b.project.invalidate(full);},
   10=>{la.pending=!la.pending;lb.pending=la.pending;a.project.invalidate(false);b.project.invalidate(false);},
   11=>{let view=if rng(&mut seed)%2==0 {"left"}else{"right"};a.release_panel(view);b.release_panel(view);ar.remove(view);br.remove(view);},
   12=>{a.project.clear_expanded_subtree(folder);b.project.clear_expanded_subtree(folder);},
   13=>{a.project.clear_listings();b.project.clear_listings();},
   _=>unreachable!()
  }
  let view=if rng(&mut seed)%2==0 {"left"}else{"right"};let poll=rng(&mut seed)%3==0;
  if a.project.stable_layout().map(|x|x.0)==old_epoch && a.retained_layout.is_some(){/* counted after actual observation */}
  let stable_before=a.project.stable_layout().map(|x|x.0);let prior_reads=la.reads;let before_b=lb.reads;
  let x=a.panel_inputs(&h,view,&mut la);b.retained_layout=None;let y=b.panel_inputs(&h,view,&mut lb);
  match (x,y){
   (Ok(x),Ok(y))=>{
    assert!(x==y,"inputs mismatch step={step} choice={choice} view={view} version={version}");
    if stable_before.is_some()&&a.project.stable_layout().map(|x|x.0)==stable_before {retained+=1;assert_eq!(la.reads,prior_reads);assert_eq!(lb.reads,before_b,"retained certificate missed required read step {step}");}
    for p in ["src","src/deep","vendor","vendor/lib","docs","other",""]{assert_eq!(a.project.folder_for_row(p),b.project.folder_for_row(p),"alias step {step}");}
    match (a.panel_root(view,x,poll),b.panel_root(view,y,poll)){
     (Some(r),Some(s))=>{let u=serde_json::to_vec(&*r).unwrap();let v=serde_json::to_vec(&*s).unwrap();assert_eq!(u,v,"wire step {step}");exact_bytes+=u.len();ar.insert(view,r);br.insert(view,s);},
     (None,None)=>equal_skips+=1,
     _=>panic!("publish decision step {step}")
    }
   },
   (Err(x),Err(y))=>{assert_eq!(x.to_string(),y.to_string(),"error step {step}");equal_errors+=1;a.release_panel(view);b.release_panel(view);ar.remove(view);br.remove(view);},
   _=>panic!("result step {step}")
  }
 }
 println!("1200 transitions={transitions:?} snapshots={snapshots} retained={retained} equal_poll_skips={equal_skips} equal_errors={equal_errors} exact_wire_bytes={exact_bytes} read_counts={}/{}",la.reads,lb.reads);
}
