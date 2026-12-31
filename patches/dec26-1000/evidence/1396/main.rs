use std::hint::black_box;
mod old{include!("old-helper.rs");pub fn find(row:&[String],q:&str)->bool{row_matches(row,q)}}
mod new{include!("new-helper.rs");pub fn find(row:&[String],q:&str)->bool{row_matches(row,q)}}
fn cpu()->u64{let t=rustix::time::clock_gettime(rustix::time::ClockId::ThreadCPUTime);t.tv_sec as u64*1_000_000_000+t.tv_nsec as u64}
fn make(bytes:usize,case:&str)->(Vec<String>,String){let mut s="x".repeat(bytes);let q=match case{
 "early"=>{s.insert_str(0,"NEEDLE");"needle"},
 "late"=>{s.push_str("NEEDLE");"needle"},
 "boundary"=>{s.insert_str(4095.min(bytes),"NEEDLE");"needle"},
 "miss"=>"needle",
 "dense"=>{s="a".repeat(bytes);s.insert_str(bytes/2,"BAAAAAAA");"baaaaaaa"},
 "dense-miss"=>{s="a".repeat(bytes);"baaaaaaa"},
 "unicode"=>{s.insert_str(0,"Key İ ΟΣ");"key"},
 "unicode-miss"=>{s.insert_str(0,"Key İ ΟΣ");"missing"},
 "unicode-end"=>{s.push_str("Key İ ΟΣ");"key"},
 "upper"=>{s=s.to_uppercase();"needle"},
 "short"=>{s="Lowercase Path/file.txt".repeat(bytes/20+1);s.truncate(bytes);"file"},
 _=>unreachable!()};(vec![s],q.to_owned())}
fn verify(){let mut r=0x12345678u64;let mut rand=|n:usize|{r^=r<<13;r^=r>>7;r^=r<<17;r as usize%n};
 for _ in 0..1200{let mut s="x".repeat(128*1024+rand(256));let pieces=["abc","ABC","K","İ","ΟΣ","\n","NEEDLE","aAAAAA","🦀",""];
 let pos=rand(s.len());let insert=pieces[rand(pieces.len())];s.insert_str(pos,insert);
 let q=pieces[rand(pieces.len())].to_lowercase();let expected=s.to_lowercase().contains(&q);let row=vec![s];assert_eq!(new::find(&row,&q),expected);assert_eq!(old::find(&row,&q),expected);
 }
 for x in [0,1,4094,4095,4096,4097,131072]{let mut s="x".repeat(256*1024);s.insert_str(x,"NEEDLE");for q in ["needle","NEEDLE","need","needle-x","missing",""]{let exp=s.to_lowercase().contains(q);assert_eq!(new::find(std::slice::from_ref(&s),q),exp);}}
 println!("1200 randomized long-cell exact cases and prefix boundaries passed");
}
fn hwm()->u64{std::fs::read_to_string("/proc/self/status").unwrap().lines().find(|l|l.starts_with("VmHWM:")).unwrap().split_ascii_whitespace().nth(1).unwrap().parse().unwrap()}
fn paired(n:usize,kind:&str){
 let (row,q)=make(n,kind);assert_eq!(old::find(&row,&q),new::find(&row,&q));
 let calls=(10_000_000/n.max(1)).clamp(12,50000);
 let measure=|f:fn(&[String],&str)->bool|{let t=cpu();for _ in 0..calls{black_box(f(black_box(&row),black_box(&q)));}(cpu()-t)as f64/1000./calls as f64};
 for i in 0..7{let(a,b,c)=if i%2==0{(measure(old::find),measure(old::find),measure(new::find))}else{let c=measure(new::find);let b=measure(old::find);let a=measure(old::find);(a,b,c)};println!("PAIR {n} {kind} {a:.5} {b:.5} {c:.5}");}
}
fn wide(){
 let rows=(0..32).map(|_|(0..2).map(|_|"x".repeat(128*1024)).collect::<Vec<_>>()).collect::<Vec<_>>();
 let q="needle";
 let measure=|f:fn(&[String],&str)->bool|{let t=cpu();for _ in 0..20{let count=rows.iter().filter(|row|f(black_box(row),black_box(q))).count();assert_eq!(count,0);black_box(count);}(cpu()-t)as f64/1000./20.};
 for i in 0..7{let(a,b,c)=if i%2==0{(measure(old::find),measure(old::find),measure(new::find))}else{let c=measure(new::find);let b=measure(old::find);let a=measure(old::find);(a,b,c)};println!("WIDE 32x2 cells128KiB total8MiB oldA{a:.3} oldB{b:.3} new{c:.3} us");}
}
fn main(){let a=std::env::args().collect::<Vec<_>>();if a[1]=="test"{verify();return;}if a[1]=="wide"{wide();return;}
 let n:usize=a[2].parse().unwrap();let kind=a[3].as_str();if a[1]=="pair"{paired(n,kind);return;}let(row,q)=make(n,kind);if a[1].ends_with("mem"){let before=hwm();let f=if a[1]=="oldmem"{old::find}else{new::find};let result=f(&row,&q);println!("{} n{} {} HWM{}→{} result{}",a[1],n,kind,before,hwm(),result);return;}let expected=row[0].to_lowercase().contains(&q);assert_eq!(old::find(&row,&q),expected);assert_eq!(new::find(&row,&q),expected);
 let calls=(50_000_000/n.max(1)).clamp(50,300000);
 let f=if a[1]=="old"{old::find}else{new::find};let t=cpu();for _ in 0..calls{black_box(f(black_box(&row),black_box(&q)));}println!("{} n{} {} expected{} calls{} us{:.5}",a[1],n,kind,expected,calls,(cpu()-t)as f64/1000./calls as f64);
}
