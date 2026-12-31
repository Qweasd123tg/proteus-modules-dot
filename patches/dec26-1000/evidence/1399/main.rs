use std::hint::black_box;
type Pixels=f32;
fn px(v:f32)->Pixels{v}
mod old{use super::*;include!("old.rs");pub fn calc(s:&str,l:f32,f:impl FnMut(&str)->f32)->f32{measure_label_width(s,l,f)}}
mod new{use super::*;include!("new.rs");pub fn calc(s:&str,l:f32,f:impl FnMut(&str)->f32)->f32{measure_label_width(s,l,f)}}
fn cpu()->u64{let t=rustix::time::clock_gettime(rustix::time::ClockId::ThreadCPUTime);t.tv_sec as u64*1_000_000_000+t.tv_nsec as u64}
fn shape(line:&str)->f32{black_box(line.len())as f32}
fn parity(s:&str,limit:f32){let mut a=Vec::new();let mut b=Vec::new();let x=old::calc(s,limit,|line|{a.push(line.to_owned());line.len()as f32});let y=new::calc(s,limit,|line|{b.push(line.to_owned());line.len()as f32});assert_eq!(x,y,"len{} limit{}",s.len(),limit);assert_eq!(a,b);}
fn verify(){
 for s in ["","\n","\r","\r\n","a\r","a\r\n","a\n\n","\r\r\n","🦀\r\nx","текст\n","\r\n\r\n"]{for l in [0.,1.,2.,1024.,3000.]{parity(s,l);}}
 for n in [1022,1023,1024,1025,1026,1027,2048,1<<20]{for tail in ["","\n","\r","\r\n","\nshort","\r\nnext\r\n"]{let s="x".repeat(n)+tail;for l in [0.,20.,1024.,2000.]{parity(&s,l);}}}
 let mut r=0xdeadbeef12345678u64;let mut rand=|n:usize|{r^=r<<13;r^=r>>7;r^=r<<17;r as usize%n};
 for _ in 0..12000{let mut s=String::new();for _ in 0..rand(128){s.push_str(["a","\r","\n","\r\n","🦀"," ","字"][rand(7)]);}if rand(3)==0{s.push_str(&"x".repeat(rand(1040)));}parity(&s,rand(1500)as f32);}
 println!("12000 exact line/shape-call/result cases + long boundaries passed");
}
fn case(n:usize,kind:&str)->(String,f32){match kind{
 "short"=>("GPT Astra 6.3 fast".into(),300.),
 "small-lines"=>("model alpha\r\nother model\n".repeat(n),300.),
 "long"=>("x".repeat(n),300.),
 "suffix"=>("x".repeat(1000)+"\n"+&"x".repeat(n),300.),
 "suffix-fit"=>("x".repeat(3)+"\r\n"+&"x".repeat(n),300.),
 "crlf"=>("x".repeat(1024)+"\r\n",2000.),
 _=>unreachable!()}}
fn main(){let a=std::env::args().collect::<Vec<_>>();if a[1]=="test"{verify();return;}let n:usize=a[1].parse().unwrap();let kind=a[2].as_str();let(s,l)=case(n,kind);parity(&s,l);
 let calls=(50_000_000/s.len().max(1)).clamp(200,300000);
 let old=|s:&str|old::calc(s,l,shape);let new=|s:&str|new::calc(s,l,shape);
 let measure=|f:&dyn Fn(&str)->f32|{let t=cpu();for _ in 0..calls{black_box(f(black_box(&s)));}(cpu()-t)as f64/1000./calls as f64};
 for i in 0..7{let(a,b,c)=if i%2==0{(measure(&old),measure(&old),measure(&new))}else{let c=measure(&new);let b=measure(&old);let a=measure(&old);(a,b,c)};println!("PAIR {n} {kind} {a:.7} {b:.7} {c:.7}");}
}
