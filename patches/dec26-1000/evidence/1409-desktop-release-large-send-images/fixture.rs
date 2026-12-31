use std::{io::{BufRead, BufReader, Read, Write}, net::{TcpListener, TcpStream}, sync::mpsc, path::{Path,PathBuf}, thread, time::{Duration,Instant},hint::black_box};
use anyhow::{Result,anyhow};
use proteus_contracts::{app_protocol::{StdioOutput,http::SendRequest},domain::{ImageAttachment,MAX_IMAGE_BYTES}};
use serde::Serialize;
use serde_json::Value;
mod startup_trace {pub fn span(_: &str) {}}
struct Api {agent:ureq::Agent,origin:String,token:String}
impl Api {
    pub fn send_old(&self, request: &SendRequest) -> Result<Value> {
        let path = "/send-async";
        let response = self.command_response_old(path, None, request, None)?;
        proteus_client_common::response::required_command_value(response)
            .map_err(|error| anyhow!("{path}: {error}"))
    }

    fn command_response_old<B: Serialize>(
        &self,
        path: &str,
        session_dir: Option<&Path>,
        body: &B,
        timeout: Option<Duration>,
    ) -> Result<StdioOutput> {
        let _trace = crate::startup_trace::span(path);
        let mut request = self
            .agent
            .post(format!("{}{path}", self.origin))
            .header("Authorization", format!("Bearer {}", self.token));
        if let Some(dir) = session_dir {
            request = request.query("session_dir", dir.to_string_lossy());
        }
        if let Some(timeout) = timeout {
            request = request.config().timeout_global(Some(timeout)).build();
        }
        let response = request.send_json(body)?;
        let status = response.status();
        let text = response.into_body().into_with_config().read_to_string()?;
        serde_json::from_str(&text).map_err(|_| anyhow!("POST {path} failed with {status}: {text}"))
    }
    pub fn send(&self, request: &SendRequest) -> Result<Value> {
        let path = "/send-async";
        let response = self.command_response(path, None, request, None)?;
        proteus_client_common::response::required_command_value(response)
            .map_err(|error| anyhow!("{path}: {error}"))
    }

    /// Release a large temporary base64 copy only after building the exact
    /// HTTP body. Keep the ordinary small-send path; the caller still has its
    /// original draft for recovery if applicable.
    pub(crate) fn send_releasing_large_images(&self, request: &mut SendRequest) -> Result<Value> {
        if request
            .images
            .iter()
            .map(|image| image.data.len())
            .sum::<usize>()
            < 256 * 1024
        {
            return self.send(request);
        }
        let path = "/send-async";
        let response = self.command_response_with(path, None, None, |builder| {
            let body = ureq::SendBody::from_json(request)?;
            request.images = Vec::new();
            builder.send(body)
        })?;
        proteus_client_common::response::required_command_value(response)
            .map_err(|error| anyhow!("{path}: {error}"))
    }

    fn command_response<B: Serialize>(
        &self,
        path: &str,
        session_dir: Option<&Path>,
        body: &B,
        timeout: Option<Duration>,
    ) -> Result<StdioOutput> {
        self.command_response_with(path, session_dir, timeout, |request| request.send_json(body))
    }

    fn command_response_with(
        &self,
        path: &str,
        session_dir: Option<&Path>,
        timeout: Option<Duration>,
        send: impl FnOnce(
            ureq::RequestBuilder<ureq::typestate::WithBody>,
        ) -> std::result::Result<ureq::http::Response<ureq::Body>, ureq::Error>,
    ) -> Result<StdioOutput> {
        let _trace = crate::startup_trace::span(path);
        let mut request = self
            .agent
            .post(format!("{}{path}", self.origin))
            .header("Authorization", format!("Bearer {}", self.token));
        if let Some(dir) = session_dir {
            request = request.query("session_dir", dir.to_string_lossy());
        }
        if let Some(timeout) = timeout {
            request = request.config().timeout_global(Some(timeout)).build();
        }
        let response = send(request)?;
        let status = response.status();
        let text = response.into_body().into_with_config().read_to_string()?;
        serde_json::from_str(&text).map_err(|_| anyhow!("POST {path} failed with {status}: {text}"))
    }
}
fn agent(origin:String,deadline:Duration)->Api {Api{agent:ureq::Agent::config_builder().proxy(None).http_status_as_error(false).timeout_global(Some(deadline)).build().into(),origin,token:"synthetic".into()}}
fn raw(n:usize,kind:usize)->Vec<u8>{let mut raw=vec![0;n];for(i,b)in raw.iter_mut().enumerate(){*b=(i%251) as u8;}let prefix=match kind%4 {0=>b"\x89PNG\r\n\x1a\n".as_slice(),1=>b"\xff\xd8\xff".as_slice(),2=>b"GIF89a".as_slice(),_=>b"RIFF\0\0\0\0WEBP".as_slice()};raw[..prefix.len()].copy_from_slice(prefix);raw}
fn request(raws:&[Vec<u8>], text:&str)->SendRequest {SendRequest{id:Some("fixture-1".into()),text:text.into(),images:raws.iter().enumerate().map(|(i,raw)|ImageAttachment::from_bytes(format!("image\"🦀{i}\n"),raw).unwrap()).collect(),options:Default::default(),session_dir:PathBuf::from("/synthetic/path with spaces")}}
const SUCCESS:&str=r#"{"type":"response","id":"fixture-1","ok":true,"output":{"accepted":true},"error":null}"#;
const REJECT:&str=r#"{"type":"response","id":"fixture-1","ok":false,"error":"synthetic rejection"}"#;
fn read_headers(stream:&TcpStream)->(BufReader<&TcpStream>,Vec<String>,usize){let mut reader=BufReader::new(stream);let mut headers=Vec::new();let mut length=None;loop{let mut line=String::new();assert_ne!(reader.read_line(&mut line).unwrap(),0);if line=="\r\n"{break;}if let Some((n,v))=line.split_once(':'){if n.eq_ignore_ascii_case("content-length"){length=Some(v.trim().parse::<usize>().unwrap());}}headers.push(line);}assert_eq!(headers[0],"POST /send-async HTTP/1.1\r\n");assert!(headers.iter().any(|v|v.to_ascii_lowercase()=="content-type: application/json; charset=utf-8\r\n"));assert!(headers.iter().any(|v|v=="authorization: Bearer synthetic\r\n"||v=="Authorization: Bearer synthetic\r\n"));(reader,headers,length.unwrap())}
fn respond(s:&mut TcpStream,status:u16,body:&str){write!(s,"HTTP/1.1 {status} Test\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{body}",body.len()).unwrap();}
fn call(new:bool,raws:&[Vec<u8>],text:&str,status:u16,body:&str)->(Result<Value,String>, Vec<u8>,Vec<String>,usize){let listener=TcpListener::bind("127.0.0.1:0").unwrap();let origin=format!("http://{}",listener.local_addr().unwrap());let reply=body.to_owned();let server=thread::spawn(move||{let(mut s,_)=listener.accept().unwrap();s.set_read_timeout(Some(Duration::from_secs(3))).unwrap();let(mut reader,mut headers,len)=read_headers(&s);let mut payload=vec![0;len];reader.read_exact(&mut payload).unwrap();drop(reader);headers.retain(|h|!h.to_ascii_lowercase().starts_with("host:"));respond(&mut s,status,&reply);(payload,headers)});let api=agent(origin,Duration::from_secs(3));let mut req=request(raws,text);let response=if new{api.send_releasing_large_images(&mut req)}else{api.send_old(&req)}.map_err(|e|format!("{e:#}"));let count=req.images.len();assert_eq!(req.text,text);assert_eq!(req.id.as_deref(),Some("fixture-1"));assert_eq!(req.session_dir,PathBuf::from("/synthetic/path with spaces"));let(payload,headers)=server.join().unwrap();(response,payload,headers,count)}
fn sample()->(usize,usize){let x=std::fs::read_to_string("/proc/self/smaps_rollup").unwrap();let h=std::fs::read_to_string("/proc/self/status").unwrap();fn get(s:&str,key:&str)->usize{s.lines().find_map(|line|line.strip_prefix(key).map(|v|v.split_ascii_whitespace().next().unwrap().parse().unwrap())).unwrap()}(get(&x,"Pss_Anon:"),get(&h,"VmHWM:"))}
fn memory(new:bool,n:usize){let raw=raw(n,0);let raws=vec![raw];let mut req=request(&raws,"slow receipt");let base=sample();let listener=TcpListener::bind("127.0.0.1:0").unwrap();let origin=format!("http://{}",listener.local_addr().unwrap());let(server_ready,client_ready)=mpsc::sync_channel(0);let(release,wait)=mpsc::sync_channel(0);let server=thread::spawn(move||{let(mut s,_)=listener.accept().unwrap();let(mut r,_,mut len)=read_headers(&s);let mut buf=[0;65536];while len>0{let n=len.min(buf.len());r.read_exact(&mut buf[..n]).unwrap();len-=n;}drop(r);server_ready.send(()).unwrap();wait.recv_timeout(Duration::from_secs(4)).unwrap();respond(&mut s,200,SUCCESS);});let probe=thread::spawn(move||{client_ready.recv_timeout(Duration::from_secs(4)).unwrap();let phase=sample();release.send(()).unwrap();phase});let api=agent(origin,Duration::from_secs(4));let result=if new{api.send_releasing_large_images(&mut req)}else{api.send_old(&req)}.unwrap();assert_eq!(result["accepted"],true);let phase=probe.join().unwrap();server.join().unwrap();println!("{new},{n},{},{},{},{},{}",base.0,base.1,phase.0,phase.1,req.images.iter().map(|i|i.data.capacity()).sum::<usize>());black_box((&raws,&req));}
fn cpu_ns()->u128{let mut t=libc::timespec{tv_sec:0,tv_nsec:0};assert_eq!(unsafe{libc::clock_gettime(libc::CLOCK_PROCESS_CPUTIME_ID,&mut t)},0);t.tv_sec as u128*1_000_000_000+t.tv_nsec as u128}
fn bench(){for len in [0,4096,65536,4*1024*1024]{let raws=if len==0{vec![]}else{vec![raw(len,0)]};let reps=if len==0{20}else if len==4096{12}else if len==65536{8}else{2};for i in 0..9{let order=match i%6{0=>["A0","B","A1"],1=>["B","A1","A0"],2=>["A1","A0","B"],3=>["A0","A1","B"],4=>["A1","B","A0"],_=>["B","A0","A1"]};for arm in order{let cpu=cpu_ns();let wall=Instant::now();for _ in 0..reps{assert_eq!(call(arm=="B",&raws,"ordinary",200,SUCCESS).0.unwrap()["accepted"],true);}println!("{len},{i},{arm},{},{}",(cpu_ns()-cpu)/reps as u128,wall.elapsed().as_nanos()/reps as u128);}}}}
fn timeout(new:bool)->(String,usize){let l=TcpListener::bind("127.0.0.1:0").unwrap();let origin=format!("http://{}",l.local_addr().unwrap());let (release,wait)=mpsc::channel();let s=thread::spawn(move||{let(s,_)=l.accept().unwrap();let(mut r,_,len)=read_headers(&s);let mut b=vec![0;len];r.read_exact(&mut b).unwrap();let _=wait.recv_timeout(Duration::from_secs(3));});let api=agent(origin,Duration::from_millis(100));let mut req=request(&[raw(256*1024,0)],"timeout");let e=if new{api.send_releasing_large_images(&mut req)}else{api.send_old(&req)}.unwrap_err();assert!(matches!(e.downcast_ref::<ureq::Error>(),Some(ureq::Error::Timeout(_))));let _=release.send(());s.join().unwrap();(e.to_string(),req.images.len())}
fn call_many(raws:&[Vec<u8>], new:bool, reps:usize)->(u128,u128) {
 let listener=TcpListener::bind("127.0.0.1:0").unwrap();let origin=format!("http://{}",listener.local_addr().unwrap());
 let server=thread::spawn(move||{let(mut s,_)=listener.accept().unwrap();s.set_nodelay(true).unwrap();s.set_read_timeout(Some(Duration::from_secs(5))).unwrap();let mut buf=[0;65536];for i in 0..reps {let(mut r,_,mut n)=read_headers(&s);while n!=0 {let k=n.min(buf.len());r.read_exact(&mut buf[..k]).unwrap();n-=k;}drop(r);let connection=if i+1==reps{"close"}else{"keep-alive"};write!(s,"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: {connection}\r\n\r\n{SUCCESS}",SUCCESS.len()).unwrap();}});
 let api=agent(origin,Duration::from_secs(5));let cpu=cpu_ns();let wall=Instant::now();for _ in 0..reps {let mut req=request(raws,"persistent ordinary");let result=if new{api.send_releasing_large_images(&mut req)}else{api.send_old(&req)}.unwrap();assert_eq!(result["accepted"],true);black_box(&req);}server.join().unwrap();((cpu_ns()-cpu)/reps as u128,wall.elapsed().as_nanos()/reps as u128)
}
fn persistent(){for len in [0,256,4096,65536,4*1024*1024] {let raws=if len==0{vec![]}else{vec![raw(len,0)]};let reps=match len{0|256|4096=>128,65536=>64,_=>4};for i in 0..9 {let order=match i%6{0=>["A0","B","A1"],1=>["B","A1","A0"],2=>["A1","A0","B"],3=>["A0","A1","B"],4=>["A1","B","A0"],_=>["B","A0","A1"]};for arm in order {let(cpu,wall)=call_many(&raws,arm=="B",reps);println!("{len},{i},{arm},{cpu},{wall}");}}}}
fn main(){let args=std::env::args().collect::<Vec<_>>();if args.get(1).map(String::as_str)==Some("bench"){bench();return;}if args.get(1).map(String::as_str)==Some("persistent"){persistent();return;}if args.get(1).map(String::as_str)==Some("mem"){memory(args[2]=="B",args[3].parse().unwrap());return;}let mut cases=0;for raws in [vec![],vec![raw(12,0)],vec![raw(4096,1)],vec![raw(65536,2)],vec![raw(196605,0)],vec![raw(196606,0)],vec![raw(196607,0)],vec![raw(98302,0),raw(98302,1)],vec![raw(98303,0),raw(98303,1)],vec![raw(MAX_IMAGE_BYTES,3)],(0..4).map(|i|raw(MAX_IMAGE_BYTES/4,i)).collect()] {for (status,body) in [(200,SUCCESS),(200,REJECT),(500,"not-json: error"),(409,REJECT)]{for text in ["","hello\r\n🦀\\quote\"\t"]{let a=call(false,&raws,text,status,body);let b=call(true,&raws,text,status,body);assert_eq!(a.0,b.0);assert_eq!(a.1,b.1);assert_eq!(a.2,b.2);assert_eq!(a.3,raws.len());assert_eq!(b.3,if raws.iter().map(|x|x.len().div_ceil(3)*4).sum::<usize>()>=256*1024{0}else{raws.len()});let req:SendRequest=serde_json::from_slice(&b.1).unwrap();assert_eq!(req.images.len(),raws.len());for (attachment,raw) in req.images.iter().zip(&raws){assert_eq!(attachment.decode().unwrap(),*raw);}cases+=1;}}}let a=timeout(false);let b=timeout(true);assert_eq!(a.0,b.0);assert_eq!(a.1,1);assert_eq!(b.1,0);use std::os::unix::ffi::OsStringExt;let api=agent("http://127.0.0.1:1".into(),Duration::from_secs(1));let mut req=request(&[raw(256*1024,0)],"bad-path");req.session_dir=std::ffi::OsString::from_vec(vec![255]).into();let a=api.send_old(&req).unwrap_err();let b=api.send_releasing_large_images(&mut req).unwrap_err();assert_eq!(a.to_string(),b.to_string());assert_eq!(req.images.len(),1);println!("{cases} exact status/body/headers/reconstructed typed request and image byte comparisons; matching timeout error, serialization failure retains images");}
