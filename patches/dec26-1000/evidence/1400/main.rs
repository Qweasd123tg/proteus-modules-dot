use std::time::Instant;
use std::hint::black_box;
fn hwm()->u64{std::fs::read_to_string("/proc/self/status").unwrap().lines().find_map(|s|s.strip_prefix("VmHWM:")).unwrap().split_whitespace().next().unwrap().parse().unwrap()}
fn cpu()->u64{std::fs::read_to_string("/proc/thread-self/schedstat").unwrap().split_whitespace().next().unwrap().parse().unwrap()}
fn verify(){
let mut count=0;
for code in [None,Some(""),Some(" x α😀\r\n \0"),Some("a\u{1b}[31m")]{
 for result in [None,Some(""),Some(" \t"),Some(" α\r\n "),Some(" \u{1b}[32mresult\u{1b}[0m \n"),Some("\0x"),Some("\u{1b}[31m")]{
 for given in [false,true]{for completed in [false,true]{for k in 0..2{
 let code=code.map(|s|Rc::new(s.to_owned()));let out=result.map(str::to_owned);
 let a=old::Live::make(code.clone(),out.clone(),given,completed);let b=new::Live::make(code.clone(),out,given,completed);
 assert_eq!(a.copy(k,|s|s.map(str::to_owned)),b.copy(k,|s|s.map(str::to_owned)));count+=1;
 }}}
 }
}
let code=Rc::new("const α=1;".repeat(10000));let b=new::Live::make(Some(code.clone()),None,false,true);
b.copy(0,|s|{let s=s.unwrap();assert_eq!(s.as_ptr(),code.as_ptr());b.snapshot.borrow_mut().take();assert_eq!(s,code.as_str());});
assert_eq!(Rc::strong_count(&code),1);
println!("{count} exact old/new copy outcomes incl NUL/ANSI/whitespace plus owner transfer during callback");
}
// Test-only synchronous sink. Preserve the actual clipboard preflight NUL filtering.
// OS clipboard transfer/output retention is not measured.
fn sink(s:Option<&str>,record:bool)->usize{
 let Some(s)=s else{return 0};
 let v=if s.as_bytes().contains(&0){Cow::Owned(s.replace('\0',""))}else{Cow::Borrowed(s)};
 if record{black_box(v.as_ref().to_owned()).len()}else{black_box(v.as_ref()).len()}
}
fn batch(new:bool,n:usize,reps:usize,kind:usize,given:bool,record:bool,nul:bool)->(f64,f64,usize,u64,u64){
let raw=if nul{format!("{}\0","x".repeat(n.saturating_sub(1)))}else{"x".repeat(n)};
let code=Rc::new(raw.clone());
let mut sum=0;
if new{
 let v=new::Live::make(Some(code),Some(raw),given,true);let initial=hwm();let c=cpu();let t=Instant::now();
 for _ in 0..reps{sum+=black_box(&v).copy(kind,|s|sink(s,record))}
 (t.elapsed().as_nanos()as f64/reps as f64,(cpu()-c)as f64/reps as f64,sum,initial,hwm())
}else{
 let v=old::Live::make(Some(code),Some(raw),given,true);let initial=hwm();let c=cpu();let t=Instant::now();
 for _ in 0..reps{sum+=black_box(&v).copy(kind,|s|sink(s,record))}
 (t.elapsed().as_nanos()as f64/reps as f64,(cpu()-c)as f64/reps as f64,sum,initial,hwm())
}
}
fn main(){
 let a:Vec<_>=std::env::args().collect();if a.len()==1{verify();return}
 let n=a[2].parse().unwrap();let reps=a[3].parse().unwrap();let k=a[4].parse().unwrap();let g=a[5]=="given";let record=a[6]=="record";let nul=a[7]=="nul";
 if a[1]=="control"{for _ in 0..7{let x=batch(false,n,reps,k,g,record,nul);let y=batch(false,n,reps,k,g,record,nul);let z=batch(true,n,reps,k,g,record,nul);let q=batch(false,n,reps,k,g,record,nul);assert_eq!(x.2,z.2);println!("wall aa {:.3} b {:.3}; cpu aa {:.3} b {:.3}; ns {:.1} {:.1}",y.0/((x.0+q.0)/2.),z.0/((x.0+q.0)/2.),y.1/((x.1+q.1)/2.),z.1/((x.1+q.1)/2.),x.0,z.0);}return}
 let b=batch(a[1]=="new",n,reps,k,g,record,nul);println!("{} {n} {reps} {k} {g} {record} {nul} ns={} cpu={} sum={} initial={} peak={}",a[1],b.0,b.1,b.2,b.3,b.4);
}
