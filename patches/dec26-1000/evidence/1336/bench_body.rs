use std::{collections::HashSet,hint::black_box,time::{Instant,Duration},sync::Arc};
fn cpu()->u128{std::fs::read_to_string("/proc/thread-self/schedstat").unwrap().split_whitespace().next().unwrap().parse().unwrap()}
#[inline(never)] fn sample(n:usize,g:usize,sc:bool,q:&str,area:usize,iters:usize,parity:bool)->(u128,u128,u64){
 let cards=session_catalog::prepare_catalog::<Arc<str>>((0..n).map(|i|wire::Chat{id:format!("id-{i}"),title:format!("session {i}"),workspace:"workspace".into(),project:uuid::Uuid::from_u128((if sc{i%g}else{i*g/n}+1)as u128),running:i%73==0,pending:0,updated_at_ms:0}).collect());
 let groups=catalog::session_groups(&cards);let mut drawer=session_catalog::SessionDrawer::default();let folds=HashSet::new();
 let layout=drawer.rows(&cards,&groups,q,&folds);let mut sum=0u64;
 let rows:Vec<_>=if parity{(0..=layout.len).collect()}else{(0..64.min(layout.len)).map(|i| match area {0=>i,1=>(layout.len/2+i)%layout.len,_=>layout.len-1-i}).collect()};
 std::thread::sleep(Duration::from_millis(2));let start=cpu();let t=Instant::now();
 for i in 0..iters{
   let row=black_box(rows[i%rows.len()]);
   match layout.line(row,black_box(&groups)){Some(session_catalog::SessionLine::Chat(i))=>sum=sum.wrapping_mul(31).wrapping_add(i as u64),Some(session_catalog::SessionLine::Project{first,count,open})=>sum=sum.wrapping_mul(31).wrapping_add(first as u64+count as u64+open as u64),None=>sum=sum.wrapping_mul(31).wrapping_add(u64::MAX)}
 }
 let w=t.elapsed().as_nanos();std::thread::sleep(Duration::from_millis(2));(w,cpu()-start,black_box(sum))
}
fn main(){
 let modes=[
 ("tiny-first",8,2,true,"",0,500_000),
 ("tiny-last",8,2,false,"",2,500_000),
 ("normal-contig-mid",512,4,false,"",1,100_000),
 ("normal-scatter-last",512,4,true,"",2,100_000),
 ("wide-contig-first",50_000,1,false,"",0,100_000),
 ("wide-contig-mid",50_000,1,false,"",1,20_000),
 ("wide-contig-last",50_000,1,false,"",2,20_000),
 ("wide-scatter-last",50_000,2,true,"",2,20_000),
 ("wide-filter-last",50_000,1,false,"session",2,500_000),
 ("many-project-last",4096,2048,true,"",2,500_000),
 ];
 let arg=std::env::args().nth(1).unwrap();
 if arg=="parity"{for (name,n,g,sc,q,area,_) in modes{
   let (_,_,k)=sample(n,g,sc,q,area,n+g+1,true);println!("{name} {k}");
 }return;}
 for (name,n,g,sc,q,area,iters) in modes{if arg==name{let(w,c,k)=sample(n,g,sc,q,area,iters,false);println!("{name} {:.3} {:.3} {k}",w as f64/iters as f64,c as f64/iters as f64);}}
}
