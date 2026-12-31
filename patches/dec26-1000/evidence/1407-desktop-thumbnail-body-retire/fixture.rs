use std::{io::{self,Read,BufRead,BufReader,Write},net::{TcpListener,TcpStream},sync::{Arc,Weak},thread,time::{Duration,Instant}};
const MAX_IMAGE_BYTES:usize=5*1024*1024;
/// Only the original thumbnail owner can finish this read. A disappeared
/// Weak owner cannot return; a new waiter has its own ticket and read. Check
/// between reads, not during a blocked socket operation.
struct OwnedImageReader<'a, R> {
    inner: R,
    owner: &'a Weak<()>,
}

impl<R: Read> Read for OwnedImageReader<'_, R> {
    fn read(&mut self, bytes: &mut [u8]) -> io::Result<usize> {
        if self.owner.strong_count() == 0 {
            return Err(io::Error::new(io::ErrorKind::ConnectionAborted, "image owner retired"));
        }
        self.inner.read(bytes)
    }
}

fn read_image_body(body: ureq::Body, owner: Option<&Weak<()>>) -> std::result::Result<Vec<u8>, ureq::Error> {
    let body = body.into_with_config().limit(MAX_IMAGE_BYTES as u64);
    let Some(owner) = owner else { return body.read_to_vec() };
    let mut reader = OwnedImageReader { inner: body.reader(), owner };
    let mut bytes = Vec::new();
    // Preserve ureq's own size/framing/timeout errors on a surviving owner.
    reader.read_to_end(&mut bytes).map_err(ureq::Error::from)?;
    Ok(bytes)
}


fn agent()->ureq::Agent { ureq::Agent::config_builder().http_status_as_error(false).timeout_global(Some(Duration::from_secs(3))).proxy(None).build().into() }
fn req(stream:&TcpStream){let mut r=BufReader::new(stream.try_clone().unwrap());let mut b=String::new();loop{b.clear();r.read_line(&mut b).unwrap();if b=="\r\n"||b.is_empty(){break;}}}
fn start(len:usize, advertised:usize, chunks:usize, chunked:bool, status:u16)->(String,thread::JoinHandle<usize>){
 let listener=TcpListener::bind("127.0.0.1:0").unwrap();let origin=format!("http://{}",listener.local_addr().unwrap());
 let worker=thread::spawn(move||{let(mut s,_)=listener.accept().unwrap();s.set_write_timeout(Some(Duration::from_secs(3))).unwrap();req(&s);
 let hdr=if chunked {format!("HTTP/1.1 {status} Test\r\nContent-Type: image/png\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\n")}else{format!("HTTP/1.1 {status} Test\r\nContent-Type: image/png\r\nContent-Length: {advertised}\r\nConnection: close\r\n\r\n")};s.write_all(hdr.as_bytes()).unwrap();let mut sent=0;let mut buf=vec![0;chunks];while sent<len {let count=(len-sent).min(buf.len());for (i,b) in buf[..count].iter_mut().enumerate(){*b=((sent+i)%251) as u8;}if chunked&&write!(s,"{count:x}\r\n").is_err(){break;}if s.write_all(&buf[..count]).is_err(){break;}sent+=count;if chunked&&s.write_all(b"\r\n").is_err(){break;}}
 if sent==len&&chunked{let _=s.write_all(b"0\r\n\r\n");}sent});(origin,worker)
}
fn get(len:usize,advertised:usize,chunks:usize,chunked:bool,owner:Option<&Weak<()>>)->(Result<Vec<u8>,String>,usize){let(origin,server)=start(len,advertised,chunks,chunked,200);let body=agent().get(format!("{origin}/image?session_dir=synthetic&path=fixture")).call().unwrap().into_body();let result=read_image_body(body,owner).map_err(|e|format!("{e}"));(result,server.join().unwrap())}
// Fixture-only counter at actual HTTP body Read boundary. Dropping its strong
// owner after cutoff makes old path finish and new path stop on the next read.
struct ReadProbe<R>{inner:R,owner:Option<Arc<()>>,count:usize,cutoff:usize,calls:usize}
impl<R:Read> Read for ReadProbe<R>{fn read(&mut self,b:&mut[u8])->io::Result<usize>{let n=self.inner.read(b)?;self.calls+=1;self.count+=n;if self.count>=self.cutoff{self.owner.take();}Ok(n)}}
fn retire(new:bool,cutoff:usize)->(usize,usize,usize,u128,String){let(origin,server)=start(4*1024*1024,4*1024*1024,8192,false,200);let body=agent().get(format!("{origin}/image?session_dir=synthetic&path=fixture")).call().unwrap().into_body().into_with_config().limit(MAX_IMAGE_BYTES as u64);let owner=Arc::new(());let weak=Arc::downgrade(&owner);let mut probe=ReadProbe{inner:body.reader(),owner:Some(owner),count:0,cutoff,calls:0};let mut bytes=Vec::new();let t=Instant::now();let result=if new{OwnedImageReader{inner:&mut probe,owner:&weak}.read_to_end(&mut bytes)}else{probe.read_to_end(&mut bytes)};let elapsed=t.elapsed().as_micros();let count=probe.count;let calls=probe.calls;drop(probe);let sent=server.join().unwrap();let label=match result {Ok(n)=>format!("ok:{n}"),Err(e)=>format!("{:?}:{e}",e.kind())};(count,calls,sent,elapsed,label)}

fn status_control(status:u16, owner:Option<&Weak<()>>) -> String {
 let (origin,server)=start(32,32,8,false,status);
 let response=agent().get(format!("{origin}/image")).call().unwrap();
 let status=response.status();assert!(!status.is_success());
 let body=response.into_body().into_with_config().read_to_string().unwrap_or_default();
 // Success-body owner route is not consulted on status errors, as in Api.
 std::hint::black_box(owner);let error=format!("GET /image failed with {status}: {body}");server.join().unwrap();error
}
fn timeout_control(owner:Option<&Weak<()>>) -> String {
 let listener=TcpListener::bind("127.0.0.1:0").unwrap();let origin=format!("http://{}",listener.local_addr().unwrap());let (done,wait)=std::sync::mpsc::channel();
 let server=thread::spawn(move||{let (mut s,_)=listener.accept().unwrap();req(&s);s.write_all(b"HTTP/1.1 200 OK\r\nContent-Type: image/png\r\nContent-Length: 10000\r\n\r\nx").unwrap();let _=wait.recv_timeout(Duration::from_secs(3));});
 let body=agent().get(format!("{origin}/image")).config().timeout_global(Some(Duration::from_millis(100))).build().call().unwrap().into_body();
 let err=read_image_body(body,owner).unwrap_err();let _=done.send(());server.join().unwrap();assert!(matches!(&err,ureq::Error::Timeout(_)),"{err:?}");err.to_string()
}
fn pool_control()->Result<(),String>{
 let listener=TcpListener::bind("127.0.0.1:0").unwrap();let origin=format!("http://{}",listener.local_addr().unwrap());
 let server=thread::spawn(move||->Result<(),String>{let(mut first,_)=listener.accept().unwrap();req(&first);first.set_read_timeout(Some(Duration::from_secs(3))).unwrap();first.write_all(b"HTTP/1.1 200 OK\r\nContent-Type: image/png\r\nContent-Length: 4194304\r\n\r\n").unwrap();first.write_all(&[42;8192]).unwrap();
 let mut b=[0;128];match first.read(&mut b){Ok(0)=>{},Err(e) if matches!(e.kind(),io::ErrorKind::ConnectionReset|io::ErrorKind::ConnectionAborted)=>{},other=>return Err(format!("abandoned first socket not closed: {other:?}"))};
 listener.set_nonblocking(true).unwrap();let until=Instant::now()+Duration::from_secs(3);let(mut second,_)=loop{match listener.accept(){Ok(v)=>break v,Err(e) if e.kind()==io::ErrorKind::WouldBlock&&Instant::now()<until=>thread::sleep(Duration::from_millis(2)),Err(e)=>return Err(e.to_string())}};req(&second);
 second.write_all(b"HTTP/1.1 200 OK\r\nContent-Type: image/png\r\nContent-Length: 2\r\nConnection: close\r\n\r\nab").unwrap();Ok(())});
 let agent=agent();let body=agent.get(format!("{origin}/image")).call().unwrap().into_body().into_with_config().limit(MAX_IMAGE_BYTES as u64);let owner=Arc::new(());let weak=Arc::downgrade(&owner);let mut probe=ReadProbe{inner:body.reader(),owner:Some(owner),count:0,cutoff:1,calls:0};let mut bytes=Vec::new();assert!(OwnedImageReader{inner:&mut probe,owner:&weak}.read_to_end(&mut bytes).is_err());drop(probe);
 let body=agent.get(format!("{origin}/image")).call().map_err(|e|e.to_string())?.into_body();assert_eq!(read_image_body(body,None).unwrap(),b"ab");server.join().unwrap()
}
fn cpu_ns()->u128 {let mut ts=libc::timespec{tv_sec:0,tv_nsec:0};assert_eq!(unsafe{libc::clock_gettime(libc::CLOCK_PROCESS_CPUTIME_ID,&mut ts)},0);ts.tv_sec as u128*1_000_000_000+ts.tv_nsec as u128}
fn bench(){let owner=Arc::new(());let weak=Arc::downgrade(&owner);for len in [64,65536,4*1024*1024] {let reps=if len==64{12}else if len==65536{6}else{2};for i in 0..9 {let order=match i%6{0=>["A0","B","A1"],1=>["B","A1","A0"],2=>["A1","A0","B"],3=>["A0","A1","B"],4=>["A1","B","A0"],_=>["B","A0","A1"]};for arm in order{let cpu=cpu_ns();let wall=Instant::now();for _ in 0..reps{let result=get(len,len,8192,false,(arm=="B").then_some(&weak)).0;assert_eq!(result.unwrap().len(),len);}println!("{len},{i},{arm},{},{}",(cpu_ns()-cpu)/reps as u128,wall.elapsed().as_nanos()/reps as u128);}}}}
fn main(){if std::env::args().nth(1).as_deref()==Some("bench"){bench();return;} let owner=Arc::new(());let weak=Arc::downgrade(&owner);let mut n=0;for len in [0,1,4095,4096,8193,131072,MAX_IMAGE_BYTES-1,MAX_IMAGE_BYTES,MAX_IMAGE_BYTES+1] {for chunked in [false,true] {for chunks in [8192,65536] {let a=get(len,len,chunks,chunked,None).0;let b=get(len,len,chunks,chunked,Some(&weak)).0;assert_eq!(a,b,"{len} {chunked} {chunks}");if let Ok(bytes)=a{assert_eq!(bytes.len(),len);assert!(bytes.iter().enumerate().all(|(i,b)|*b==(i%251) as u8));}n+=1;}}}
 for (len,adv) in [(1,100),(8192,16384),(MAX_IMAGE_BYTES-1,MAX_IMAGE_BYTES)]{let a=get(len,adv,8192,false,None).0;let b=get(len,adv,8192,false,Some(&weak)).0;assert_eq!(a,b);assert!(a.is_err());n+=1;}
 for code in [404,500]{assert_eq!(status_control(code,None),status_control(code,Some(&weak)));n+=1;} assert_eq!(timeout_control(None),timeout_control(Some(&weak)));n+=1; pool_control().unwrap(); println!("{n} exact live HTTP bytes/framing/limit/error/status/timeout comparisons; abandoned keep-alive connection closed; subsequent request succeeded");
 for cutoff in [1,8192,65536,262144,1024*1024]{for _ in 0..5 {for new in [false,true]{let (bytes,calls,sent,us,result)=retire(new,cutoff);assert!(if new{bytes<4*1024*1024 && result.starts_with("ConnectionAborted:")}else{bytes==4*1024*1024&&result.starts_with("ok:")});println!("{new},{cutoff},{bytes},{calls},{sent},{us},{result}");}}}
}
