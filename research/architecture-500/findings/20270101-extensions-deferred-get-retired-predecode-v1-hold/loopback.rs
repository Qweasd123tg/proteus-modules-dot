
include!("loopback_source.rs");
use std::io::{BufRead,BufReader,Write};
use std::net::{TcpListener,TcpStream};

fn accept(listener:&TcpListener,until:Instant)->TcpStream{
    loop{
        assert!(Instant::now()<until,"fixture accept deadline");
        match listener.accept(){
            Ok((stream,_))=>{
                stream.set_nonblocking(false).unwrap();
                stream.set_read_timeout(Some(Duration::from_secs(4))).unwrap();
                stream.set_write_timeout(Some(Duration::from_secs(4))).unwrap();
                return stream
            }
            Err(e) if e.kind()==std::io::ErrorKind::WouldBlock=>std::thread::sleep(Duration::from_millis(1)),
            Err(e)=>panic!("fixture accept {e}")
        }
    }
}
fn request_line(stream:&mut TcpStream)->String{
    let mut reader=BufReader::new(stream);let mut first=String::new();reader.read_line(&mut first).unwrap();
    let mut line=String::new();
    loop{line.clear();assert!(reader.read_line(&mut line).unwrap()>0);if line=="\r\n"{return first;}}
}
fn drain_slot(slots:&AtomicUsize){
    let until=Instant::now()+Duration::from_secs(4);
    while slots.load(Ordering::Acquire)!=0 {
        assert!(Instant::now()<until,"worker slot deadline");std::thread::sleep(Duration::from_millis(1));
    }
}
#[derive(Debug,PartialEq,Eq)]
struct Observation {decoded:bool,charged:bool,wire:Option<Vec<u8>>}
fn sample(new:bool,retirement:&str,body:&[u8])->Observation{
    static TEST_IN_FLIGHT:AtomicUsize=AtomicUsize::new(0);
    let listener=TcpListener::bind("127.0.0.1:0").unwrap();listener.set_nonblocking(true).unwrap();
    let origin=format!("http://{}",listener.local_addr().unwrap());
    let server=transport::Server{origin:origin.clone(),token:"fixture".into()};
    let agent=transport::agent();
    let url=transport::url(&origin,"/workspace/file",&[("path","wide.rs")],Some("/fixture"));
    let (decoded,decoding)=mpsc::channel();let (charged,charging)=mpsc::channel();
    let read=move||transport::send(&agent,&server,&url);
    let decode=move|body:String|{decoded.send(body.len()).unwrap();decode_json(body)};
    let account=move|v:&Value|{let n=response_bytes(v)?;charged.send(n).unwrap();Ok(n)};
    let pending=if new{
        ReadTransfer::start_read_accounted_new(&TEST_IN_FLIGHT,read,decode,account)
    }else{
        ReadTransfer::start_read_accounted_old(&TEST_IN_FLIGHT,move||read().and_then(decode),account)
    }.unwrap().expect("worker slot");
    let cancelled=Arc::clone(&pending.discarded);let mut reads=Reads::default();let wake=Wake::default();
    wake.without_view.store(retirement=="unscoped",Ordering::Relaxed);
    reads.requests.insert(ReadKey{revision:None,inspector:false,session:Some("/fixture".into()),workspace:None,path:"/workspace/file".into(),query:vec![("path".into(),"wide.rs".into())]},ReadEntry::Pending(pending,Arc::clone(&wake)));
    for view in ["first","sibling"]{reads.waiting_views.insert(view.into(),vec![Arc::clone(&wake)]);}
    let mut socket=accept(&listener,Instant::now()+Duration::from_secs(4));
    assert!(request_line(&mut socket).starts_with("GET /workspace/file?path=wide.rs&session_dir=%2Ffixture "));
    write!(socket,"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",body.len()).unwrap();
    socket.write_all(&body[..1024]).unwrap();
    match retirement{
        "live"=>{},
        "sibling"=>reads.retire_view("first"),
        "last"|"unscoped"=>{reads.retire_view("first");assert!(!cancelled.load(Ordering::Acquire));reads.retire_view("sibling");},
        "invalidate"=>reads.invalidate(Some("/fixture")),
        _=>panic!("retirement"),
    }
    let abandoned=matches!(retirement,"last"|"invalidate");assert_eq!(cancelled.load(Ordering::Acquire),abandoned);
    socket.write_all(&body[1024..]).unwrap();drop(socket);
    let d=decoding.recv_timeout(Duration::from_secs(4));let c=charging.recv_timeout(Duration::from_secs(4));
    let decode_expected=!abandoned||!new;
    assert_eq!(d,if decode_expected{Ok(body.len())}else{Err(mpsc::RecvTimeoutError::Disconnected)});
    assert_eq!(c,if abandoned{Err(mpsc::RecvTimeoutError::Disconnected)}else{Ok(body.len())});
    let wire=if abandoned{assert!(reads.requests.is_empty());None}
    else{
        let ReadEntry::Pending(live,_)=reads.requests.values().next().unwrap()else{panic!("pending expected")};
        let (value,bytes)=live.response.recv_timeout(Duration::from_secs(4)).unwrap().unwrap();
        let out=serde_json::to_vec(&value).unwrap();assert_eq!(out,body);assert_eq!(bytes,body.len());Some(out)
    };
    drop(reads);drain_slot(&TEST_IN_FLIGHT);
    Observation{decoded:decode_expected,charged:!abandoned,wire}
}
pub(crate) fn verify(){
    let body=crate::wire("file-escaped",512*1024);
    for retirement in ["live","sibling","last","invalidate","unscoped"]{
        let old=sample(false,retirement,&body);let new=sample(true,retirement,&body);
        assert_eq!(old.wire,new.wire);assert_eq!(old.charged,new.charged);
        println!("loopback retirement={retirement} source={} old_decode={} new_decode={} account={} delivered={}",body.len(),u8::from(old.decoded),u8::from(new.decoded),u8::from(old.charged),u8::from(old.wire.is_some()));
    }
}
