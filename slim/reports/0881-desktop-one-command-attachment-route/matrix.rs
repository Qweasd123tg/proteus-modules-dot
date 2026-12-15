use super::*;
use sha2::{Digest,Sha256};
const SRC:&str="source";
const DST:&str="destination";
const ID:&str="moving";
const SESSION:&str="/test/shared-chat";
const FOREIGN:&str="/test/other-chat";

struct Fixture{
    app:App,rt:Entity<Runtime>,view:Option<Entity<()>>,_other:Entity<()>,chat_a:Entity<Chat>,chat_b:Entity<Chat>,
    a:Host,b:Host,wire:serde_json::Value,
}
fn host(app:&App,name:&str,session_path:&str,chat:&Entity<Chat>,mode:u8)->Host{
    Host{
        identity:name.into(),session:Some(session_path.into()),api:(mode!=3).then(||Api{
            identity:name.into(),app:app.clone(),refuses:mode==2,reports_catalog_pending:mode==1,
        }),chat:chat.downgrade(),
    }
}
impl Fixture{
    fn new(mode:u8,mode_b:u8,session_path:&str)->Self{
        let mut app=App::default();
        let chat_a=app.entity(Chat{identity:"A-chat".into()});
        let chat_b=app.entity(Chat{identity:"B-chat".into()});
        let (view,other)=(app.entity(()),app.entity(()));
        let a=host(&app,"A",SESSION,&chat_a,mode);
        let b=host(&app,"B",session_path,&chat_b,mode_b);
        let rt=app.entity(Runtime{app:app.clone(),generation:5,settings:VecDeque::new(),settings_bytes:0,
            setting_running:false,views:ViewMap::default(),scopes:HashMap::new()});
        rt.update(&mut app,|r,_|{
            r.scopes.insert(SRC.into(),Scope{host:a.clone()});
            r.views.0.extend([
                (ID.into(),Attached{view:view.downgrade(),context:SRC.into(),host:a.clone()}),
                ("other".into(),Attached{view:other.downgrade(),context:SRC.into(),host:a.clone()}),
            ]);
        });
        Self{app,rt,view:Some(view),_other:other,chat_a,chat_b,a,b,wire:serde_json::json!({"reasoning":"medium","notes":["α",17]})}
    }
    fn command(&mut self,context:&str,view:Option<&str>,id:&str,path:&str,value:serde_json::Value){
        let setting=SessionSetting{id:"fixture/model-label".into(),value};
        self.rt.update(&mut self.app,|r,cx|r.set_session(context.into(),view.map(str::to_owned),id.into(),path.into(),setting,cx));
    }
    fn request(&mut self,context:&str,view:Option<&str>,id:&str){
        self.command(context,view,id,SESSION,self.wire.clone());
    }
    fn query(&mut self,context:&str,view:Option<&str>)->Option<(String,String)>{
        self.rt.update(&mut self.app,|r,_|commands::fixture_route(r,context,view)).map(|(ctx,h)|(ctx,h.identity))
    }
    fn move_view(&mut self,override_scope:bool){
        self.rt.update(&mut self.app,|r,_|{
            if let Some(view)=r.views.0.get_mut(ID){
                view.context=DST.into();view.host=self.b.clone();
            }
            if override_scope {
                r.scopes.insert(DST.into(),Scope{host:host(&r.app,"override",SESSION,&self.chat_b,1)});
            }
        });
    }
    fn detach_view(&mut self){self.rt.update(&mut self.app,|r,_|{r.views.0.remove(ID);});}
    fn close_view(&mut self){self.view=None;}
    fn restart(&mut self){self.rt.update(&mut self.app,|r,_|r.generation+=1);}
    fn count(&self)->usize{self.rt.0.borrow().views.count()}
    fn finish(&self)->Vec<Event>{self.app.finish();self.app.trace()}
}
fn contexts(events:&[Event])->Vec<(&str,&str,&str)>{
    events.iter().filter_map(|e| match e{
        Event::Result(ctx,id,_,_,err)=>Some((ctx.as_str(),id.as_str(),err.as_deref().unwrap_or(""))),
        _=>None,
    }).collect()
}
fn calls(events:&[Event])->Vec<&str>{
    events.iter().filter_map(|e|match e{Event::Call(id,_,_)=>Some(id.as_str()),_=>None}).collect()
}
fn applies(events:&[Event])->Vec<(&str,bool)>{
    events.iter().filter_map(|e| match e{Event::Apply(id,_,pending)=>Some((id.as_str(),*pending)),_=>None}).collect()
}
#[test]
fn route_follows_surviving_attachment_then_installed_scope_with_no_source_fallback(){
    let mut f=Fixture::new(0,0,SESSION);
    let before=f.count();
    assert_eq!(f.query(SRC,Some(ID)),Some((SRC.into(),"A".into())));
    let current=f.count()-before;
    println!("route-lookups mounted {current}");
    assert!([1,2].contains(&current));
    f.move_view(false);
    assert_eq!(f.query(SRC,Some(ID)),Some((DST.into(),"B".into())));
    assert_eq!(f.query(SRC,Some("other")),Some((SRC.into(),"A".into())));
    assert_eq!(f.query(SRC,None),Some((SRC.into(),"A".into())));
    f.move_view(true);
    assert_eq!(f.query(SRC,Some(ID)),Some((DST.into(),"override".into())));
    assert_eq!(f.query(DST,None),Some((DST.into(),"override".into())));
    f.close_view();
    assert_eq!(f.query(SRC,Some(ID)),None,"a dead attachment does not inherit the old scope");
    assert_eq!(f.query(DST,Some("unknown")),None,"a missing attachment does not inherit a known scope");
}
#[test]
fn in_flight_reply_and_queued_request_have_separate_route_observations(){
    let mut f=Fixture::new(0,1,SESSION);
    f.request(SRC,Some(ID),"first");
    f.app.tick(); // accepted by source; driver leaves the response pending
    f.request(SRC,Some(ID),"second");
    f.move_view(false); // destination scope not published yet
    let out=f.finish();
    assert_eq!(calls(&out),["A","B"]);
    assert_eq!(applies(&out),[("B-chat",false),("B-chat",true)]);
    assert_eq!(contexts(&out),[(DST,"first",""),(DST,"second","")]);
    for (_,event) in out.iter().enumerate().filter(|(_,e)|matches!(e,Event::Call(..))){
        let Event::Call(_,path,json)=event else{unreachable!()};
        assert_eq!(path,Path::new(SESSION));
        assert_eq!(json,&serde_json::json!({"id":"fixture/model-label","value":f.wire}));
    }
}
#[test]
fn foreign_and_closed_routes_never_apply_settings_to_a_different_chat(){
    let mut f=Fixture::new(0,0,FOREIGN);
    f.request(SRC,Some(ID),"before");
    f.app.tick();
    f.move_view(false);
    f.request(SRC,Some(ID),"foreign");
    let out=f.finish();
    assert_eq!(calls(&out),["A"]);
    assert!(applies(&out).is_empty());
    assert_eq!(contexts(&out),[(DST,"before",""),(DST,"foreign","session command targets an inactive session")]);
    let mut f=Fixture::new(0,0,SESSION);
    f.request(SRC,Some(ID),"before");
    f.app.tick();
    f.detach_view();
    f.request(SRC,Some(ID),"closed");
    let out=f.finish();
    assert_eq!(calls(&out),["A"]);
    assert!(applies(&out).is_empty());
    assert_eq!(contexts(&out),[(SRC,"before",""),(SRC,"closed","session command targets an inactive session")]);
}
#[test]
fn restart_does_not_publish_old_generation_and_current_scope_still_gets_its_reply(){
    let mut f=Fixture::new(0,1,SESSION);
    f.request(SRC,Some(ID),"stale-active");
    f.app.tick();
    f.request(SRC,Some(ID),"stale-queued");
    f.restart();
    f.move_view(false);
    f.request(SRC,Some(ID),"current");
    let out=f.finish();
    assert_eq!(calls(&out),["A","B"]);
    assert_eq!(applies(&out),[("B-chat",true)]);
    assert_eq!(contexts(&out),[(DST,"current","")]);
}
#[test]
fn failure_reports_to_only_the_owning_live_destination(){
    let mut f=Fixture::new(2,0,SESSION);
    f.request(SRC,Some(ID),"no");
    f.app.tick();
    f.move_view(true);
    let out=f.finish();
    assert_eq!(calls(&out),["A"]);
    assert!(applies(&out).is_empty());
    assert!(out.contains(&Event::Notice("B-chat".into(),"ordinary backend refusal for A".into())));
    assert_eq!(contexts(&out),[(DST,"no","ordinary backend refusal for A")]);
}
#[test]
fn queue_bounds_and_value_bytes_are_unchanged(){
    let mut f=Fixture::new(0,0,SESSION);
    f.request(SRC,Some(ID),"active");
    for i in 0..33{f.request(SRC,Some(ID),&format!("queued-{i}"));}
    let retained=f.rt.0.borrow();
    assert_eq!(retained.settings.len(),32);
    assert!(retained.settings_bytes>0);
    drop(retained);
    let out=f.finish();
    assert_eq!(calls(&out).len(),33);
    assert!(contexts(&out).contains(&(SRC,"queued-32","session command queue is full; wait for pending commands")));
    assert_eq!(f.rt.0.borrow().settings_bytes,0);
    let mut g=Fixture::new(0,0,SESSION);
    g.command(SRC,Some(ID),"too-big",SESSION,serde_json::Value::String("x".repeat(8*1024*1024+1)));
    assert_eq!(contexts(&g.finish()),[(SRC,"too-big","session command queue is full; wait for pending commands")]);
}
#[test]
fn route_result_oracle_with_ordinary_moves_liveness_and_generation(){
    let mut hash=Sha256::new();let mut count=0;
    for mode in 0_u8..4{
        for dest_mode in 0_u8..4{
            for moving in [false,true]{
                for shape in 0..5{
                    for to_session in [SESSION,FOREIGN]{
                        for generation in [false,true]{
                            let mut f=Fixture::new(mode,dest_mode,to_session);
                            let view=moving.then_some(ID);
                            f.request(SRC,view,"old");
                            f.app.tick();
                            match shape{0=>{},1=>f.move_view(false),2=>f.move_view(true),3=>f.close_view(),_=>f.detach_view()}
                            if generation{f.restart();}
                            f.request(SRC,view,"new");
                            let out=f.finish();
                            let attached=!moving || shape<3;
                            let dest=moving && (shape==1 || shape==2);
                            let result_context=if dest{DST}else{SRC};
                            let next_mode=if !dest{mode}else if shape==2{1}else{dest_mode};
                            let same_session=!dest || shape==2 || to_session==SESSION;
                            let new_sent=attached && same_session && next_mode!=3;
                            let old_sent=mode!=3;
                            let mut expected_call_ids=Vec::new();
                            if old_sent{expected_call_ids.push("A")}
                            if new_sent{expected_call_ids.push(if !dest{"A"}else if shape==2{"override"}else{"B"})}
                            assert_eq!(calls(&out),expected_call_ids,"case {mode}/{dest_mode}/{moving}/{shape}/{to_session}/{generation}");
                            let ids=contexts(&out);
                            let expected_old=if !old_sent{
                                Some((SRC,"old","session command targets an inactive session"))
                            }else if generation{
                                None
                            }else{
                                Some((result_context,"old",if mode==2{"ordinary backend refusal for A"}else{""}))
                            };
                            if let Some(old)=expected_old{assert!(ids.contains(&old),"{ids:?} expected {old:?}");}
                            else{assert!(ids.iter().all(|(_,id,_)|*id!="old"));}
                            if !new_sent{assert!(ids.contains(&(result_context,"new","session command targets an inactive session")));}
                            else{assert!(ids.iter().any(|(ctx,id,_)|*ctx==result_context&&*id=="new"));}
                            assert!(applies(&out).len()<=2);
                            let s=serde_json::to_string(&out).unwrap();
                            hash.update(format!("{mode}/{dest_mode}/{moving}/{shape}/{to_session}/{generation}/{s}\n"));
                            count+=1;
                        }
                    }
                }
            }
        }
    }
    assert_eq!(count,640);
    println!("command-route traces {count} {:x}",hash.finalize());
}
