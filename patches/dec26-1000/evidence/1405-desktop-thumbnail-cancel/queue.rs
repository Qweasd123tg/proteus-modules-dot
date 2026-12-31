use std::{sync::{Arc,Weak,atomic::{AtomicBool,Ordering}},marker::PhantomData,collections::VecDeque,path::PathBuf,time::Instant,hint::black_box};
struct Chat;
struct WeakEntity<T>(PhantomData<T>);
impl<T> WeakEntity<T>{fn new_invalid()->Self{Self(PhantomData)}}
#[derive(Clone,Debug,PartialEq,Eq)]
struct Key{connection:u64,dir:PathBuf,id:String,edge:u32}
#[path="queue-old.rs"] mod old;
#[path="queue-new.rs"] mod new;
fn main(){
 let owner=Arc::new(());
 new::verify();
 for n in [1,8,64,512]{
 let reps=if n>64{300}else if n>8{3000}else{50000};
 let measure=|new:bool|{
   let cpu=||std::fs::read_to_string("/proc/thread-self/schedstat").unwrap().split_whitespace().next().unwrap().parse::<u64>().unwrap();let t=cpu();
   for _ in 0..reps{
     if new{new::run_distinct(black_box(n),&owner)}else{old::run_distinct(black_box(n),&owner)}
   }
   (cpu()-t)as f64/1e3/reps as f64
 };
 for i in 0..7 {let(a,b,c)=if i%2==0{(measure(false),measure(false),measure(true))}else{let c=measure(true);(measure(false),measure(false),c)};println!("queue n={n} A={a:.3} A={b:.3} B={c:.3}");}
 }
}
