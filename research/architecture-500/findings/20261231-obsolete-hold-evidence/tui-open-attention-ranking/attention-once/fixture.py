from pathlib import Path
d=Path('<PHASE_ROOT>/tui-open-attention-once')
s=Path('<PHASE_ROOT>/tui-open-ranking-v2/linked.rs').read_text()
o=(d/'after/packages/cli-rs/crates/tui/src/dialogs/open.rs').read_text()
# Exact original rank body and old_rows/dedup retained from independently checked
# actual Open fixture; replace only the previously rejected sparse helper.
i=s.index('/// Loaded session records are already unique.')
j=s.index('fn old_rows<',i)
a=o.index('/// Dispatch the attention projection once')
b=o.index('thread_local! {',a)
s=s[:i]+o[a:b]+s[j:]
s=s.replace('ranked_open_sessions(store,recent,matched,only,tabs,current)','ranked_open_sessions(store,old_rows(store,recent,matched),only,tabs,current)')
s=s.replace('fn run(runtime:&tokio::runtime::Runtime,n:usize,mixed:bool,query:bool,overlap:bool,asks:bool,placeholders:usize,no_reply:bool){','fn run(runtime:&tokio::runtime::Runtime,n:usize,mixed:bool,query:bool,overlap:bool,ask_case:&str,placeholders:usize,no_reply:bool){')
old='''    if asks {
        for i in 0..n.min(5) {let id=SessionID(format!("ses_{i:032x}")); if i%2==0{perm(&data,i+1,&id)}else{form(&data,i+1,&id)}}
        form(&data,99,&"global".into());
    }'''
new='''    match ask_case {
        "none"=>{},
        "mixed"=>{
            for i in 0..n.min(5) {let id=SessionID(format!("ses_{i:032x}")); if i%2==0{perm(&data,i+1,&id)}else{form(&data,i+1,&id)}}
            form(&data,99,&"global".into());
        },
        "global-form"=>form(&data,101,&"global".into()),
        "global-perm"=>perm(&data,102,&"global".into()),
        "unknown"=>perm(&data,103,&"ses_foreign_unknown".into()),
        "first"=>perm(&data,104,&"ses_00000000000000000000000000000000".into()),
        "last"=>perm(&data,105,&SessionID(format!("ses_{:032x}",n.saturating_sub(1)))),
        _=>unreachable!(),
    }'''
assert s.count(old)==1;s=s.replace(old,new)
s=s.replace('''      assert!(same(&aa,&bb)); assert!(state.loaded_sessions().count()==n);
      let iterations=if n<=100 {4000} else if n<=1000{200}else if n<=10000{30}else{3};''','''      assert!(same(&aa,&bb)); assert!(state.loaded_sessions().count()==n);
      assert_eq!(state.has_waiting_requests(),ask_case!="none");
      let iterations=if n==0&&no_reply {1_000_000}else if n<=10{20_000}else if n<=100{10_000}else if n<=1000{1000}else if n<=10000{50}else{8};''')
s=s.replace('{n},{mixed},{query},{overlap},{asks},{placeholders}', '{n},{mixed},{query},{overlap},{ask_case},{placeholders}')
s=s.replace('''     form(&data,99,&"global".into());
   }''','''     form(&data,99,&"global".into());
     if seed%4==0 {perm(&data,103,&"global".into());}
     if seed%4==2 {perm(&data,104,&"ses_foreign_unknown".into());}
   }''')
# Add a separate actual transition fixture to ensure observed raw list state, mark
# priority, global permission and local form promises across publish and settle.
marker='fn main(){'
i=s.index(marker)
transition='''fn transitions(runtime:&tokio::runtime::Runtime)->usize {
    let d=mk_data(runtime);
    let root=SessionID("ses_root".into());let child=SessionID("ses_child".into());let glob=SessionID("global".into());
    for (id,parent) in [(root.clone(),None),(child.clone(),Some(root.clone())),(glob.clone(),None)] {
        let mut s=SessionInfo::default();s.id=id;s.parent_id=parent;s.location.directory="/work".into();d.remember(s);
    }
    let tabs=HashSet::from([root.0.clone()]);
    let mut checks=0;
    let mut check=|waiting:bool,mark:Option<char>,gm:Option<char>| {
        d.read(|state|{
            assert_eq!(state.has_waiting_requests(),waiting);
            assert_eq!(attention(state,&root),mark);assert_eq!(attention(state,&child),mark);assert_eq!(attention(state,&glob),gm);
            for only in [true,false] {for curr in [None,Some(root.as_str())] {
                let old=ranked_sessions(state.loaded_sessions().map(|s|(s,attention(state,&s.id))),only,&tabs,curr);
                let new=ranked_open_sessions(state,state.loaded_sessions(),only,&tabs,curr);
                assert!(same(&old,&new));checks+=1;
            }}
        });
    };
    check(false,None,None);
    form(&d,1,&child);check(true,Some('?'),None);
    perm(&d,2,&child);check(true,Some('!'),None);
    emit(&d,3,"permission.replied",json!({"sessionID":child,"requestID":"perm_2","reply":"once"}));check(true,Some('?'),None);
    emit(&d,4,"form.cancelled",json!({"id":"form_1","sessionID":child}));check(false,None,None);
    form(&d,5,&glob);check(true,None,None);
    perm(&d,6,&glob);check(true,None,Some('!'));
    emit(&d,7,"permission.replied",json!({"sessionID":glob,"requestID":"perm_6","reply":"once"}));check(true,None,None);
    emit(&d,8,"form.cancelled",json!({"id":"form_5","sessionID":glob}));check(false,None,None);
    checks
}
'''
s=s[:i]+transition+s[i:]
s=s.replace(''' let mut checks=0;
 for n in [0,1,8,9,25,49,50,51,100,256,1024]''',''' let mut checks=transitions(&runtime);
 for n in [0,1,8,9,25,49,50,51,100,256,1024]''')
i=s.index(' for n in [0,10,49,50,51] {',s.index('fn main(){'))
s=s[:i]+''' // Ordinary cold/warm, both modes, and nonempty global/unknown/first/last.
 for n in [0,10,50] {
   for q in [false,true] {run(&runtime,n,false,q,false,"none",0,false);}
 }
 for case in ["global-form","global-perm","unknown","first","last","mixed"] {
   for n in [10,50] {run(&runtime,n,false,false,true,case,0,false);}
 }
 // Short query path, with actual 50-reply input and nonempty published requests.
 for case in ["last","global-form","global-perm"] {
   run(&runtime,10,false,true,false,case,0,false);
 }
 for q in [false,true] {run(&runtime,50,true,q,false,"mixed",0,false);}
 for n in [0,10] {run(&runtime,n,false,false,false,"none",256,false);}
 for n in [0,10] {run(&runtime,n,false,false,false,"none",0,true);}
 for n in [1000,10000,50000] {
   for q in [false,true] {run(&runtime,n,false,q,false,"none",0,false);}
 }
 for n in [1000,10000] {
   for q in [false,true] {run(&runtime,n,true,q,true,"mixed",0,false);}
 }
}
'''
(d/'linked.rs').write_text(s)
build=Path('<PHASE_ROOT>/tui-open-attention-next/build-linked.py').read_text().replace('<PHASE_ROOT>/tui-open-attention-next','<PHASE_ROOT>/tui-open-attention-once')
(d/'build-linked.py').write_text(build)
