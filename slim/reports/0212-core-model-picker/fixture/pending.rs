
// Hold one synthetic provider answer while real Local and Cached reads publish.
use tokio::sync::Notify;
pub static ARRIVED:Notify=Notify::const_new();
pub static RELEASE:Notify=Notify::const_new();
type Summary=proteus_contracts::app_protocol::config::ConfigSummary;
fn assert_row(s:&Summary,expect:&str) {
    let rows=s.model_options.iter().filter(|m|m.provider=="open").collect::<Vec<_>>();
    match expect {
        "empty"|"error"=> assert!(rows.is_empty()),
        "fallback" => assert_eq!(rows[0].label,"shared"),
        "memory"|"disk"|"new"=>assert_eq!(rows[0].label,format!("open/{expect}:second")),
        _=>panic!()
    }
    assert_eq!(s.model_catalog_error.is_some(),expect=="error");
}
fn take_trace(t:&Trace)->Vec<String>{std::mem::take(&mut *t.lock().unwrap())}
async fn pending_case(batch:u8,state:&str,response:&str) {
    cache::reset();
    let (server,trace)=server(Some("z"),Some(("open","shared")),Some("low"),batch,response);
    let k=key("open",batch);
    let old=catalog("open","disk");
    let new=catalog("open","new");
    match state {
        "disk"=>cache::seed(k,"file",Some(old.clone())),
        "missing"=>{},
        "stale+"=>cache::seed(k,"stale",Some(catalog("open","memory"))),
        "stale-"=>cache::seed(k,"stale",None),
        "stale0"=>cache::seed(k,"stale",Some(blank())),
        _=>panic!()
    }
    let observe=async {
        ARRIVED.notified().await;
        let held=take_trace(&trace);
        assert_eq!(held,["lookup:open","connect:open","discover:open"]);
        println!("{}",json!(["held",batch,state,response,held,states(batch),cache::disk(k)]));
        for (i,scope) in ["cached","local","cached"].into_iter().enumerate() {
            let (s,pending)=server.resolve(scope).await;
            let trace=take_trace(&trace);
            assert_eq!(trace,expected_local(scope,Some("open")));
            assert_eq!(pending,matches!(state,"missing"|"stale-") || (state=="disk" && i==0));
            assert_row(&s,match state{
                "stale+"=>"memory","stale0"=>"empty","disk" if i!=0=>"disk",_=>"fallback"
            });
            let disk=cache::disk(k);
            assert_eq!(disk,if state=="disk"{Some(old.clone())}else{None});
            println!("{}",json!(["during",batch,state,response,i,scope,trace,pending,states(batch),disk,s]));
        }
        RELEASE.notify_one();
    };
    let ((active,pending),_)=tokio::join!(server.resolve("active"),observe);
    assert!(!pending);
    let mut expected=Vec::new();
    if response=="error" {expected.push("lookup:open".to_string());}
    push_lookups(&mut expected,Some("open"),false);
    let trail=take_trace(&trace);
    assert_eq!(trail,expected);
    let end=match (response,state) {
        ("error","disk")=>"disk",("error","stale+")=>"memory",("error","stale0")=>"empty",
        ("error",_)=>"error",("none",_)=>"fallback",("new",_)=>"new",("empty",_)=>"empty",_=>panic!()
    };
    let disk=cache::disk(k);
    let expected_disk=match response{
        "new"=>Some(new),"empty"=>Some(blank()),"error" if state=="disk"=>Some(old),_=>None
    };
    assert_eq!(disk,expected_disk);
    assert_row(&active,end);
    println!("{}",json!(["publish",batch,state,response,trail,pending,states(batch),disk,active]));
    for (i,scope) in ["cached","local","local"].into_iter().enumerate() {
        if i==2 {cache::reset();}
        let (s,pending)=server.resolve(scope).await;
        let trail=take_trace(&trace);
        assert_eq!(trail,expected_local(scope,Some("open")));
        let unknown=if i==2{disk.is_none()}else{end=="error"};
        assert_eq!(pending,unknown);
        assert_row(&s,if unknown{"fallback"}else{end});
        assert_eq!(cache::disk(k),disk);
        println!("{}",json!(["after",batch,state,response,i,scope,trail,pending,states(batch),disk,s]));
    }
}
pub async fn run() {
    let mut batch=2;
    for state in ["missing","stale-","stale+","stale0","disk"] {
        for response in ["none","new","empty","error"] {
            tokio::time::timeout(std::time::Duration::from_secs(10),pending_case(batch,state,response)).await.unwrap();
            batch+=1;
        }
    }
    assert_eq!(batch,22);
}
