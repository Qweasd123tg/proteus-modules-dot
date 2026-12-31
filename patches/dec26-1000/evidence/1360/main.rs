fn keys(n:usize,k:usize,mode:&str)->Vec<String>{
 let mut v:Vec<_>=(0..n).map(|i|format!("card-{i:06}")).collect();
 if mode=="last"{v.reverse();}
 if mode=="root"{return vec!["root".to_owned()];}
 v.truncate(k); v
}
#[test]fn exact_outcomes(){
 for n in [1,4,127,128,129,512,2048] {
  for d in [0,1,n/2,n] {
   for early in [false,true]{for nested in [false,true]{
    let a=old::Tree::new(n,d,early,nested);let b=new::Tree::new(n,d,early,nested);
    for k in [1,4,n] {for mode in ["first","last","root"]{
     let mut keys=keys(n,k,mode);keys.push("missing".into());
     assert_eq!(a.query(&keys),b.query(&keys));
    }}
   }}
  }
 }
}
fn main(){
 let args:Vec<_>=std::env::args().collect();let mode=&args[1];let n:usize=args[2].parse().unwrap();let d:usize=args[3].parse().unwrap();let k:usize=args[4].parse().unwrap();let order=&args[5];let early=args[6]=="early";let nested=args[7]=="nested";let loops:usize=args[8].parse().unwrap();
 if mode=="size"{println!("{} {}",std::mem::size_of::<old::Held>(),std::mem::size_of::<new::Held>());return;}
 let keys=keys(n,k,order);
 let ns=if mode=="old" {
  let a=old::Tree::new(n,d,early,nested);let t=std::time::Instant::now();
  for _ in 0..loops{std::hint::black_box(a.query(std::hint::black_box(&keys)));}
  t.elapsed().as_nanos()
 }else{
  let b=new::Tree::new(n,d,early,nested);let t=std::time::Instant::now();
  for _ in 0..loops{std::hint::black_box(b.query(std::hint::black_box(&keys)));}
  t.elapsed().as_nanos()
 };
 println!("{ns}");
}
