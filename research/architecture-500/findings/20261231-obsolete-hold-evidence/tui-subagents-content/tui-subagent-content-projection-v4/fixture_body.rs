#[inline(never)]
fn old_update(data:&Data, session:&SessionID, filter:bool, active:bool, state:&mut State) {
    if !active {
        state.entries.clear();
        if state.was_active { state.centered=None; state.selected=0; }
        state.was_active=false;
        return;
    }
    state.entries=data.read(|store|project_entries(store,session,filter));
    // Original postlude.
    if state.centered.as_ref()!=Some(session) && !state.entries.is_empty() {
        let next=state.entries.iter().position(|entry|entry.current).unwrap_or(0);
        state.centered=Some(session.clone());state.selected=next;state.scroll_to_index(next,true);
    }
    state.was_active=true;
    if state.selected>=state.entries.len() {
        let last=state.entries.len().saturating_sub(1);state.move_to(last,false);
    }
}
#[inline(never)]
fn new_update(data:&Data, session:&SessionID, filter:bool, active:bool, state:&mut State, changes:Option<&Changes>)->bool {
    if !active {
        state.entries.clear();
        if state.was_active { state.centered=None; state.selected=0; }
        state.was_active=false;state.revision=None;
        return false;
    }
    let (revision,reusable)=match changes.and_then(Changes::content_handoff) {
        Some(handoff)=> {
            let revision=data.flushed_revision();
            (revision,state.reusable(filter,revision,Some(handoff)))
        },
        None=>(None,false),
    };
    let entries=(!reusable).then(||data.read(|store|project_entries(store,session,filter)));
    if let Some(entries)=entries {state.entries=entries;}
    state.revision=revision;
    // Same postlude (plus filter witness).
    if state.centered.as_ref()!=Some(session) && !state.entries.is_empty() {
        let next=state.entries.iter().position(|entry|entry.current).unwrap_or(0);
        state.centered=Some(session.clone());state.selected=next;state.scroll_to_index(next,true);
    }
    state.was_active=true;
    state.filter=filter;
    if state.selected>=state.entries.len() {
        let last=state.entries.len().saturating_sub(1);state.move_to(last,false);
    }
    reusable
}
fn same(a:&State,b:&State) {
    assert_eq!(a.entries,b.entries);assert_eq!(a.selected,b.selected);assert_eq!(a.offset,b.offset);
    assert_eq!(a.centered,b.centered);assert_eq!(a.was_active,b.was_active);
}
fn id(i:usize)->SessionID {SessionID(format!("ses_{i:032x}"))}
fn info(i:usize,parent:Option<usize>,seed:usize)->SessionInfo {
    let mut s=SessionInfo::default();s.id=id(i);s.parent_id=parent.map(id);
    s.title=Some(format!("Review @explore subagent {} {}",i,seed));
    s.time.created=(i+1) as f64;s.time.updated=((i*3+seed)%17) as f64;
    s.project_id="proj_a".into();s.location.directory="/work".into();s
}
fn emit(data:&Data, n:usize, kind:&str, body:Value, loc:&str) {
    let dur=body.get("sessionID").filter(|_|kind.starts_with("session.")).map(|owner|json!({"aggregateID":owner,"seq":n,"version":1}));
    let mut wire=json!({"id":format!("evt_{n}"),"created":n,"type":kind,"location":{"directory":loc},"data":body});
    if let Some(dur)=dur {wire["durable"]=dur;}
    data.apply([serde_json::from_value::<V2Event>(wire).unwrap()]);
}
fn start_text(d:&Data, n:&mut usize, root:&SessionID) {
    *n+=1;emit(d,*n,"session.step.started",json!({"sessionID":root,"assistantMessageID":"msg_a","agent":"build","model":{"providerID":"p","id":"m"},"started":*n}),"/work");
    *n+=1;emit(d,*n,"session.text.started",json!({"sessionID":root,"assistantMessageID":"msg_a","ordinal":0}),"/work");
}
fn delta(d:&Data,n:&mut usize,root:&SessionID) {
    *n+=1;emit(d,*n,"session.text.delta",json!({"sessionID":root,"assistantMessageID":"msg_a","ordinal":0,"delta":"x"}),"/work");
}
fn new_data(runtime:&tokio::runtime::Runtime,total:usize,family:usize)->Data {
    let d=Data::new(Client::with_transport("http://localhost:4096",Arc::new(Memory::new(vec![]))).unwrap(),Options{directory:"/work".into(),..Default::default()},runtime.handle().clone(),||Ok(()));
    for i in 0..total {
        let parent= if i==0 {None} else if i<=family {Some(if i%5==0 {i-1}else{0})} else if (i-family-1)%4==0 {None}else{Some(i-(i-family-1)%4)};
        d.remember(info(i,parent,0));
        if i>0 && i<=family && i%3!=0 {d.set_status(&id(i),SessionStatus::Running);}
    }
    d
}
fn take<'a>(d:&'a Data,seen:&mut u64,dirty:&'a mut Dirty)->Changes<'a> {
    let from=*seen;let (to,flushed)=d.take_changes_certified(dirty);*seen=to;
    if flushed {Changes::with_handoff(dirty,d,from,to)} else {Changes::new(dirty,d)}
}
fn replay(runtime:&tokio::runtime::Runtime) {
    let mut checks=0;
    for seed in 0..16 {
        let data=new_data(runtime,32,8);let root=id(0);
        let mut sequence=10_000+seed*100;start_text(&data,&mut sequence,&root);
        let mut dirty=Dirty::default();let mut seen=0;
        let mut a=State::default();let mut b=State::default();let filter=seed%3!=0;let current=if seed%2==0 {root.clone()} else {id(2)};
        {let c=take(&data,&mut seen,&mut dirty);assert!(c.content_handoff().is_none());}
        old_update(&data,&current,filter,true,&mut a);assert!(!new_update(&data,&current,filter,true,&mut b,None));same(&a,&b);checks+=1;
        assert_eq!(b.revision,None);
        for i in 0..5 {
            delta(&data,&mut sequence,&root);let c=take(&data,&mut seen,&mut dirty);assert!(c.content_handoff().is_some());
            old_update(&data,&current,filter,true,&mut a);assert_eq!(new_update(&data,&current,filter,true,&mut b,Some(&c)),i!=0);same(&a,&b);checks+=1;
        }
        // Relevant outer and pure-content nested before the outer projection.
        data.remember(info(2,Some(0),seed+20));
        let mut outer_dirty=Dirty::default();let outer=take(&data,&mut seen,&mut outer_dirty);assert!(outer.content_handoff().is_none());
        delta(&data,&mut sequence,&root);let inner=take(&data,&mut seen,&mut dirty);assert!(inner.content_handoff().is_some());
        old_update(&data,&current,filter,true,&mut a);assert!(!new_update(&data,&current,filter,true,&mut b,Some(&inner)));same(&a,&b);checks+=1;
        old_update(&data,&current,filter,true,&mut a);assert!(!new_update(&data,&current,filter,true,&mut b,Some(&outer)));same(&a,&b);checks+=1;
        // A content handoff overtaken by a relevant write must not reuse at its older to.
        delta(&data,&mut sequence,&root);let stale=take(&data,&mut seen,&mut outer_dirty);assert!(stale.content_handoff().is_some());
        data.set_status(&id(5),SessionStatus::Idle);
        old_update(&data,&current,filter,true,&mut a);assert!(!new_update(&data,&current,filter,true,&mut b,Some(&stale)));same(&a,&b);checks+=1;
        {let c=take(&data,&mut seen,&mut dirty);assert!(c.content_handoff().is_none());old_update(&data,&current,filter,true,&mut a);assert!(!new_update(&data,&current,filter,true,&mut b,Some(&c)));same(&a,&b);checks+=1;}
        // Permission work earlier in the view publishes after the content token.
        delta(&data,&mut sequence,&root);let stale=take(&data,&mut seen,&mut outer_dirty);
        sequence+=1;emit(&data,sequence,"permission.asked",json!({"id":"per_overtake","sessionID":id(2),"action":"read","resources":["note"],"save":[]}),"/work");
        old_update(&data,&current,filter,true,&mut a);assert!(!new_update(&data,&current,filter,true,&mut b,Some(&stale)));same(&a,&b);checks+=1;
        // Direct refresh may see a relevant change not yet taken by the app.
        data.remember(info(2,Some(0),seed+1000));
        old_update(&data,&current,filter,true,&mut a);assert!(!new_update(&data,&current,filter,true,&mut b,None));same(&a,&b);checks+=1;
        {let c=take(&data,&mut seen,&mut dirty);assert!(c.content_handoff().is_none());old_update(&data,&current,filter,true,&mut a);assert!(!new_update(&data,&current,filter,true,&mut b,Some(&c)));same(&a,&b);checks+=1;}
        // Relevant parent replacement, agent selection, live job start/end,
        // permission/form/global/foreign events all fall through even if a delta shares the batch.
        data.remember(info(3,Some(2),100+seed));
        sequence+=1;emit(&data,sequence,"session.agent.selected",json!({"sessionID":id(2),"agent":"worker"}),"/work");
        sequence+=1;emit(&data,sequence,"experimental.job.updated",json!({"info":{"kind":"codemode","id":"job_test","sessionID":id(2),"status":"running","time":{"started":1}}}),"/work");
        for event in 0..5 {
            if event==1 {sequence+=1;emit(&data,sequence,"experimental.job.updated",json!({"info":{"kind":"codemode","id":"job_test","sessionID":id(2),"status":"completed","time":{"started":1}}}),"/work");}
            if event==2 {sequence+=1;emit(&data,sequence,"permission.asked",json!({"id":"per_test","sessionID":id(2),"action":"read","resources":["note"],"save":[]}),"/work");}
            if event==3 {sequence+=1;emit(&data,sequence,"form.created",json!({"form":{"id":"frm_test","sessionID":id(2),"title":"Choose","fields":[]}}),"/work");}
            if event==4 {sequence+=1;emit(&data,sequence,"form.created",json!({"form":{"id":"frm_foreign","sessionID":"global","title":"Other","fields":[]}}),"/foreign");}
            delta(&data,&mut sequence,&root);let c=take(&data,&mut seen,&mut dirty);assert!(c.content_handoff().is_none(),"event={event}");
            old_update(&data,&current,filter,true,&mut a);assert!(!new_update(&data,&current,filter,true,&mut b,Some(&c)));same(&a,&b);checks+=1;
        }
        assert_eq!(b.revision,None);
        delta(&data,&mut sequence,&root);let c=take(&data,&mut seen,&mut dirty);
        old_update(&data,&current,filter,true,&mut a);assert!(!new_update(&data,&current,filter,true,&mut b,Some(&c)));same(&a,&b);checks+=1;
        // Hover/selection invalidation still runs the exact postlude on reuse,
        // local filter toggles and close/reopen must rebuild.
        delta(&data,&mut sequence,&root);let c=take(&data,&mut seen,&mut dirty);
        a.selected=999;b.selected=999;
        old_update(&data,&current,filter,true,&mut a);assert!(new_update(&data,&current,filter,true,&mut b,Some(&c)));same(&a,&b);checks+=1;
        old_update(&data,&current,!filter,true,&mut a);assert!(!new_update(&data,&current,!filter,true,&mut b,None));same(&a,&b);checks+=1;
        old_update(&data,&current,!filter,false,&mut a);assert!(!new_update(&data,&current,!filter,false,&mut b,None));same(&a,&b);checks+=1;
        delta(&data,&mut sequence,&root);let c=take(&data,&mut seen,&mut dirty);old_update(&data,&current,!filter,true,&mut a);assert!(!new_update(&data,&current,!filter,true,&mut b,Some(&c)));same(&a,&b);checks+=1;
        // With no origin certificate (including unflushed/synthetic), never reuse.
        let unknown=Changes::new(&dirty,&data);old_update(&data,&current,!filter,true,&mut a);assert!(!new_update(&data,&current,!filter,true,&mut b,Some(&unknown)));same(&a,&b);assert_eq!(b.revision,None);checks+=1;
    }
    eprintln!("replay {checks} projection/selection pairs");
}
fn sched()->u64 {std::fs::read_to_string("/proc/thread-self/schedstat").unwrap().split_whitespace().next().unwrap().parse().unwrap()}
fn run(runtime:&tokio::runtime::Runtime,total:usize,family:usize,kind:&str,filter:bool) {
    let data=new_data(runtime,total,family);let root=id(0);let mut seq=10_000;
    start_text(&data,&mut seq,&root);let mut dirty=Dirty::default();let mut seen=0;
    {let _=take(&data,&mut seen,&mut dirty);}
    let active=kind!="hidden";
    let mut initial_a=State::default();let mut initial_b=State::default();
    old_update(&data,&root,filter,active,&mut initial_a);new_update(&data,&root,filter,active,&mut initial_b,None);same(&initial_a,&initial_b);
    // First content after local/relevant refresh establishes a real witness.
    delta(&data,&mut seq,&root);
    {let c=take(&data,&mut seen,&mut dirty);old_update(&data,&root,filter,active,&mut initial_a);assert!(!new_update(&data,&root,filter,active,&mut initial_b,Some(&c)));same(&initial_a,&initial_b);}
    let before=data.flushed_revision();
    if active {assert_eq!(initial_b.revision,before);}
    if kind=="info" {data.remember(info(0,None,99));} else {delta(&data,&mut seq,&root);}
    let c=take(&data,&mut seen,&mut dirty);
    let change=if kind=="direct" {None}else{Some(&c)};
    assert_eq!(c.content_handoff().is_some(),kind!="info");
    let ordinary_iterations=if total<=16 {100_000}else if total<=256 {6000}else if total<=1000 {1000}else{80};
    let timed=|new:bool|->(u64,u64) {
        let iterations=if kind=="content" && new {5_000_000}else if kind=="hidden" {5_000_000}else{ordinary_iterations};
        let mut state=State::default();old_update(&data,&root,filter,active,&mut state);
        if new {new_update(&data,&root,filter,active,&mut state,None);}
        let t=sched();let wall=Instant::now();
        for _ in 0..iterations {
            // Repeat the same valid isolated projection handoff with its predecessor
            // witness reset. Actual successive event handoffs tested in replay above.
            if kind=="content" {state.revision=before;}
            if new {black_box(new_update(black_box(&data),&root,filter,active,&mut state,change));}
            else {old_update(black_box(&data),&root,filter,active,&mut state);}
            black_box(&state.entries);
        }
        ((sched()-t)/iterations as u64,(wall.elapsed().as_nanos()/iterations as u128)as u64)
    };
    for k in 0..9 {
        let (a,b,c)=if k%2==0 {(timed(false),timed(true),timed(false))}else{let b=timed(true);(timed(false),b,timed(false))};
        println!("{total},{family},{kind},{filter},{k},{},{},{},{},{},{}",a.0,b.0,c.0,a.1,b.1,c.1);
    }
}
fn take_control(runtime:&tokio::runtime::Runtime,kind:&str) {
    let timed=|certified:bool|->(u64,u64) {
        let data=new_data(runtime,10,4);let mut dirty=Dirty::default();let mut seen=0;
        let iterations=if kind=="handoff-empty" {1_000_000}else{300_000};
        let t=sched();let wall=Instant::now();
        for i in 0..iterations {
            if kind=="handoff-status" {data.set_status(&id(1),if i%2==0{SessionStatus::Idle}else{SessionStatus::Running});}
            if certified {
                let from=seen;let (to,flushed)=data.take_changes_certified(&mut dirty);seen=to;
                let c=if flushed{Changes::with_handoff(&dirty,&data,from,to)}else{Changes::new(&dirty,&data)};
                black_box(&c);
            }else{
                seen=data.take_changes(&mut dirty);
                let c=Changes::new(&dirty,&data);black_box(&c);
            }
            black_box(seen);
        }
        ((sched()-t)/iterations as u64,(wall.elapsed().as_nanos()/iterations as u128)as u64)
    };
    for k in 0..9 {
        let (a,b,c)=if k%2==0{(timed(false),timed(true),timed(false))}else{let b=timed(true);(timed(false),b,timed(false))};
        println!("10,4,{kind},true,{k},{},{},{},{},{},{}",a.0,b.0,c.0,a.1,b.1,c.1);
    }
}
fn main(){
    let runtime=tokio::runtime::Builder::new_multi_thread().worker_threads(1).enable_all().build().unwrap();
    replay(&runtime);
    for (n,f) in [(1,0),(2,1),(10,4),(256,4),(1000,4),(10000,4),(1000,64)] {run(&runtime,n,f,"content",true);}
    for (n,f) in [(1,0),(2,1),(10,4),(256,4),(1000,64)] {run(&runtime,n,f,"info",true);}
    for (n,f) in [(2,1),(10,4),(256,4)] {run(&runtime,n,f,"direct",true);}
    for (n,f) in [(2,1),(10000,4)] {run(&runtime,n,f,"hidden",true);}
    run(&runtime,1000,64,"content",false);
    take_control(&runtime,"handoff-empty");
    take_control(&runtime,"handoff-status");
}
