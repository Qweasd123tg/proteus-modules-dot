use std::{fmt::Write, hint::black_box};
fn tree(n:usize,unique:usize)->String{
 let mut svg=String::from(r#"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 2000 2000">"#);
 write!(svg,"<title>document {unique}</title>").unwrap();
 for i in 0..n{let x=(i*37)%1800;let y=(i*57)%1800;
 write!(svg,r##"<path d="M{x} {y} q 12 -8 24 0 l 0 9 q -12 10 -24 0z" fill="#ff8432" stroke="blue"/>"##).unwrap();}
 svg+="</svg>";assert!(svg.len()<=1024*1024);svg
}
fn node(s:&str)->Node{
 let source=SvgSource::from(s.to_owned());
 crate::declarative::remember(&source);
 Node::Svg{source,width:80.,height:80.,baseline:None,em_size:None}
}
fn own(node:&Node)->&SvgSource{if let Node::Svg{source,..}=node{source}else{unreachable!()}}
fn cpu()->u64{let t=rustix::time::clock_gettime(rustix::time::ClockId::ThreadCPUTime);t.tv_sec as u64*1_000_000_000+t.tv_nsec as u64}
fn pss()->i64{std::fs::read_to_string("/proc/self/smaps_rollup").unwrap().lines().find(|x|x.starts_with("Pss_Anon:")).unwrap().split_ascii_whitespace().nth(1).unwrap().parse().unwrap()}
#[::core::prelude::v1::test]
fn fixture(){
 let n:usize=std::env::var("N").unwrap_or("6000".into()).parse().unwrap();
 let views:usize=std::env::var("VIEWS").unwrap_or("4".into()).parse().unwrap();
 let repeat:usize=std::env::var("REPEAT").unwrap_or("7".into()).parse().unwrap();
 let mismatch=std::env::var("MISMATCH").is_ok();
 let mut app=::gpui::TestAppContext::single();
 let renderer=app.update(|cx|cx.svg_renderer());
 let fixed=tree(n,0);let variant=tree(n,1);
 let mut roots:Vec<Node>=(0..views).map(|_|node(&fixed)).collect();
 let mut images:Vec<Images>=(0..views).map(|_|Images::default()).collect();
 app.update(|cx| for (image,root) in images.iter_mut().zip(roots.iter_mut()){image.prepare(Root::Unique(root),cx);});
 let b=pss();
 let mut samples=vec![];
 for round in 0..repeat{
 let txt=if mismatch&&round%2==0{&variant}else{&fixed};
 let mut fresh:Vec<Node>=(0..views).map(|_|node(txt)).collect();
 let witnesses:Vec<_>=fresh.iter().map(|r|own(r).downgrade()).collect();
 let c=cpu();app.update(|cx|for (image,root) in images.iter_mut().zip(fresh.iter_mut()){image.prepare(Root::Unique(root),cx);});
 roots=fresh;
 let elapsed=(cpu()-c) as f64/1e6;
 samples.push(elapsed);
 let count=witnesses.iter().filter(|w|w.upgrade().is_some()).count();
 let owners=images.iter().zip(&roots).filter(|(i,r)|i.parsed.keys().any(|k|k.0.as_str().as_ptr()==own(r).as_str().as_ptr())).count();
 println!("round {round} {} bytes {views} views cpu {elapsed:.4} live_fresh {count} canonical {owners} pss {} baseline {b}",txt.len(),pss());
 if !mismatch {assert_eq!(count,0);assert_eq!(owners,views);}
 if round==repeat-1{black_box(&roots);black_box(&images);}
 }
 samples.sort_by(f64::total_cmp);
 println!("MEDIAN {:.4}ms",samples[samples.len()/2]);
 // real native glyph/bitmap output for a valid source, retained old root stale on change.
 images[0].sync_raster_owners(&roots[0],1.);
 let raster=images[0].get(own(&roots[0]),80.,80.).unwrap();
 let frame=raster.resolve(&renderer,None).unwrap().image();
 let mut hash=0u64;for &b in frame.as_bytes(0).unwrap(){hash=hash.wrapping_mul(1099511628211)^b as u64;}
 println!("pixel hash {hash} size {:?}",frame.size(0));
}

#[::core::prelude::v1::test]
fn shared_sortable_never_mutated_still_prepared_and_unique_children_canonicalized(){
    use crate::declarative::widget::{Item,Tab};
    let mut app=::gpui::TestAppContext::single();
    let mut images=Images::default();
    let red=tree(600,0);let blue=tree(601,1);
    let mut initial=node(&red);
    app.update(|cx|images.prepare(Root::Unique(&mut initial),cx));
    let canonical=own(&initial).clone();
    let renderer=app.update(|cx|cx.svg_renderer());
    images.sync_raster_owners(&initial,1.);
    let original=images.get(&canonical,80.,80.).unwrap().resolve(&renderer,None).unwrap();
    let duplicate=node(&red);let retired=own(&duplicate).downgrade();
    let shared:Arc<[Node]>=vec![node(&red),node(&blue)].into();
    let original_shared=shared.clone();
    let shared_ptr=own(&shared[0]).as_str().as_ptr();
    let mut root=Node::Tabs{tabs:vec![
      Tab{children:vec![Node::Sortable{items:vec![Item{id:"unique".into(),children:vec![duplicate].into()},Item{id:"shared".into(),children:shared}]}]},
      Tab{children:vec![Node::Card{children:vec![node(&red)]}]}
    ]};
    app.update(|cx|images.prepare(Root::Unique(&mut root),cx));
    assert!(retired.upgrade().is_none());
    let Node::Tabs{tabs}= &root else{unreachable!()};
    let Node::Sortable{items}=&tabs[0].children[0] else{unreachable!()};
    assert_eq!(own(&items[0].children[0]).as_str().as_ptr(),canonical.as_str().as_ptr());
    assert!(Arc::ptr_eq(&items[1].children,&original_shared));
    assert_eq!(own(&original_shared[0]).as_str().as_ptr(),shared_ptr);
    assert_eq!(images.parsed.len(),2);
    images.sync_raster_owners(&root,1.);
    let same=images.get(own(&items[0].children[0]),80.,80.).unwrap().resolve(&renderer,None).unwrap();
    assert!(Arc::ptr_eq(&same,&original));
    assert_eq!(same.image().as_bytes(0),original.image().as_bytes(0));
    assert!(images.get(own(&original_shared[1]),80.,80.).unwrap().resolve(&renderer,None).is_some());
    let frozen=Node::Svg{source:SvgSource::from(red.clone()),width:80.,height:80.,baseline:None,em_size:None};
    let frozen=Rc::new(frozen); let sibling=frozen.clone();let ptr=own(&sibling).as_str().as_ptr();
    app.update(|cx|images.prepare(Root::Shared(&frozen),cx));
    assert_eq!(own(&sibling).as_str().as_ptr(),ptr);
    assert_ne!(ptr,canonical.as_str().as_ptr());
}
