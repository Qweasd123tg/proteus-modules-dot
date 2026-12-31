from pathlib import Path
d=Path('<PHASE_ROOT>/tui-open-ranking-next')
f=(d/'linked.rs').read_text()
# exact candidate source formatting only; helper code semantically identical.
s=(d/'open.final').read_text()
a=s.index('fn open_session_rows<');z=s.index('thread_local! {',a)
i=f.index('fn open_session_rows<');j=f.index('fn old_rows<',i)
f=f[:i]+s[a:z]+f[j:]
f=f.replace('use std::hint::black_box;', 'use std::hint::black_box;\nuse serde_json::json;')
f=f.replace('fn same(a:', '''fn emit(d:&Data,seq:usize,ty:&str,body:serde_json::Value){
    d.apply([serde_json::from_value::<V2Event>(json!({"id":format!("evt_{seq}"),"created":seq,
        "type":ty,"location":{"directory":"/work"},"data":body})).unwrap()]);
}
fn perm(d:&Data,seq:usize,id:&SessionID){
    emit(d,seq,"permission.asked",json!({"id":format!("perm_{seq}"),"sessionID":id,"action":"read","resources":["note"],"save":[]}));
}
fn form(d:&Data,seq:usize,id:&SessionID){
    emit(d,seq,"form.created",json!({"form":{"id":format!("form_{seq}"),"sessionID":id,"title":"Choose","fields":[]}}));
}
fn same(a:''')
f=f.replace('fn run(runtime:&tokio::runtime::Runtime,n:usize,mixed:bool,query:bool,overlap:bool){','fn run(runtime:&tokio::runtime::Runtime,n:usize,mixed:bool,query:bool,overlap:bool,asks:bool){')
f=f.replace('    let curr=Some("ses_00000000000000000000000000000000");','''    if asks {
        for i in 0..n.min(5) {let id=SessionID(format!("ses_{i:032x}")); if i%2==0{perm(&data,i+1,&id)}else{form(&data,i+1,&id)}}
        form(&data,99,&"global".into());
    }
    let curr=Some("ses_00000000000000000000000000000000");''')
f=f.replace('let iterations=if n<=100 {800} else if n<=1000{200}else if n<=10000{15}else{3};','let iterations=if n<=100 {4000} else if n<=1000{400}else if n<=10000{40}else{10};')
f=f.replace('println!("{n},{mixed},{query},{overlap},{k},{a},{b},{a2}");','println!("{n},{mixed},{query},{overlap},{asks},{k},{a},{b},{a2}");')
f=f.replace('   let (data,recent,matched,tabs)=fixture(&runtime,n,seed,true);','''   let (data,recent,matched,tabs)=fixture(&runtime,n,seed,true);
   if seed%2==0{
     for i in 0..n.min(8) {let id=SessionID(format!("ses_{i:032x}"));if i%2==0{perm(&data,i+1,&id)}else{form(&data,i+1,&id)}}
     form(&data,99,&"global".into());
   }''')
f=f.replace(' for n in [0,10,50,100,1000,10000,50000] {\n   for q in [false,true]{run(&runtime,n,false,q,false);run(&runtime,n,true,q,true);}\n }', ''' for n in [0,10,50,1000,10000,50000] {
   for q in [false,true] {
      run(&runtime,n,false,q,false,false);
      run(&runtime,n,true,q,true,true);
   }
 }''')
(d/'linked-release.rs').write_text(f)
