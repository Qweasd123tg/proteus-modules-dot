const LIMIT:usize=1<<20;
fn page(k:&str,size:usize)->String{match k{
"ascii"=>"x".repeat(size),"unicode"=>"文".repeat(size),"emoji"=>"😀".repeat(size/2),"ansi"=>"\x1b[31mhello\x1b[0m".repeat(size/14),"ansi-null"=>"\x1b[m".repeat(size/3),_=>panic!()}}
#[test]fn equivalent_batches(){
 for k in ["ascii","unicode","emoji","ansi","ansi-null"]{
  for n in [1,2,3,4]{for size in [64,LIMIT-1,LIMIT,LIMIT+1]{
   let raw=(0..n).map(|_|page(k,size)).collect::<Vec<_>>();
   for initial in ["", "😀x"] {for skipped in [false,true] {
    let init=if initial.is_empty(){String::new()}else{initial.repeat(LIMIT/3)};
    let mut a=old::seed(init.clone());let mut b=new::seed(init);
    let ar=old::apply(&mut a,old::produce(raw.clone(),skipped));let br=new::apply(&mut b,new::produce(raw.clone(),skipped));
    assert_eq!(ar,br,"{k},{n},{size},{skipped}");assert_eq!(old::out(&a),new::out(&b),"{k},{n},{size},{skipped}");
   }}
  }}
 }
}
fn memory()->(u64,u64){let s=std::fs::read_to_string("/proc/self/status").unwrap();let val=|k:&str|s.lines().find_map(|l|l.strip_prefix(k)).unwrap().split_whitespace().next().unwrap().parse().unwrap();(val("VmHWM:"),val("VmRSS:"))}
fn main(){
 let a:Vec<_>=std::env::args().collect();let old=a[1]=="old";let n:usize=a[2].parse().unwrap();let size:usize=a[3].parse().unwrap();let k=&a[4];let loops:usize=a[5].parse().unwrap();let existing=a[6]=="oldtail";
 let prototype=page(k,size);let seed=if existing{"p".repeat(LIMIT)}else{String::new()};
 let before=memory();let mut prod=0u128;let mut finish=0u128;
 for _ in 0..loops{
  if old{
   let mut out=old::seed(seed.clone());
   let t=std::time::Instant::now();let pages=old::produce((0..n).map(|_|black_box(&prototype).clone()),false);prod+=t.elapsed().as_nanos();
   let t=std::time::Instant::now();black_box(old::apply(&mut out,pages));finish+=t.elapsed().as_nanos();black_box(old::out(&out));
  }else{
   let mut out=new::seed(seed.clone());
   let t=std::time::Instant::now();let pages=new::produce((0..n).map(|_|black_box(&prototype).clone()),false);prod+=t.elapsed().as_nanos();
   let t=std::time::Instant::now();black_box(new::apply(&mut out,pages));finish+=t.elapsed().as_nanos();black_box(new::out(&out));
  }
 }
 let after=memory();println!("{prod} {finish} {} {} {} {}",before.0,before.1,after.0,after.1);
}
