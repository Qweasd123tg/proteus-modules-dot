//! Source-linked draft admission/serial preview owner and real pinned decoder fixture.
//! GPUI scheduling and atlas are not simulated; native async tests cover lifecycle.
#![allow(dead_code)]
extern crate self as gpui_kit;
use std::{hint::black_box, sync::{Arc,atomic::{AtomicUsize,Ordering::SeqCst}},time::Instant,io::Cursor,rc::Rc};
use smallvec::SmallVec;
use image::{Frame,Delay};
mod ui;
use ui::{State,Prepared,prepare,MAX_INPUT_IMAGES,MAX_IMAGE_BYTES};
type Old=ui::owner_old::State;
type New=ui::owner_new::State;

pub struct RenderImage {
    /// The ID associated with this image
    pub id: ImageId,
    /// The scale factor of this image on render.
    pub(crate) scale_factor: f32,
    data: SmallVec<[Frame; 1]>,
}
#[derive(Clone,Copy)] pub struct ImageId(pub usize);
impl RenderImage {
    pub fn new(data: impl Into<SmallVec<[Frame; 1]>>) -> Self {
        static NEXT_ID: AtomicUsize = AtomicUsize::new(0);

        Self {
            id: ImageId(NEXT_ID.fetch_add(1, SeqCst)),
            scale_factor: 1.0,
            data: data.into(),
        }
    }
    pub fn as_bytes(&self, frame_index: usize) -> Option<&[u8]> {
        self.data
            .get(frame_index)
            .map(|frame| frame.buffer().as_raw().as_slice())
    }
    pub fn delay(&self, frame_index: usize) -> Delay {
        self.data
            .get(frame_index)
            .map(|frame| frame.delay())
            .unwrap_or(Delay::from_numer_denom_ms(100, 1))
    }
    pub fn frame_count(&self) -> usize {
        self.data.len()
    }
    fn dimensions(&self,i:usize)->(u32,u32){self.data[i].buffer().dimensions()}
}
#[cfg(count_alloc)]
mod allocation {
    use std::{alloc::{GlobalAlloc,Layout,System},sync::atomic::{AtomicU64,Ordering::Relaxed}};
    pub struct Counter;
    static CALLS:AtomicU64=AtomicU64::new(0);
    static ALLOC:AtomicU64=AtomicU64::new(0);
    static FREE:AtomicU64=AtomicU64::new(0);
    unsafe impl GlobalAlloc for Counter {
        unsafe fn alloc(&self,l:Layout)->*mut u8 {
            let p=unsafe{System.alloc(l)};
            if !p.is_null(){CALLS.fetch_add(1,Relaxed);ALLOC.fetch_add(l.size() as u64,Relaxed);}
            p
        }
        unsafe fn alloc_zeroed(&self,l:Layout)->*mut u8 {
            let p=unsafe{System.alloc_zeroed(l)};
            if !p.is_null(){CALLS.fetch_add(1,Relaxed);ALLOC.fetch_add(l.size() as u64,Relaxed);}
            p
        }
        unsafe fn dealloc(&self,p:*mut u8,l:Layout) {
            FREE.fetch_add(l.size() as u64,Relaxed);unsafe{System.dealloc(p,l)}
        }
        unsafe fn realloc(&self,p:*mut u8,l:Layout,n:usize)->*mut u8 {
            let p=unsafe{System.realloc(p,l,n)};
            if !p.is_null(){CALLS.fetch_add(1,Relaxed);ALLOC.fetch_add(n as u64,Relaxed);FREE.fetch_add(l.size() as u64,Relaxed);}
            p
        }
    }
    #[global_allocator] static GLOBAL:Counter=Counter;
    pub fn snapshot()->[u64;3]{[CALLS.load(Relaxed),ALLOC.load(Relaxed),FREE.load(Relaxed)]}
    pub fn delta(before:[u64;3])->[u64;3]{let now=snapshot();std::array::from_fn(|i|now[i]-before[i])}
}

#[derive(Clone)] struct Input {name:String,bytes:Vec<u8>}
fn encode_png(w:u32,h:u32)->Vec<u8>{
    let mut bytes=Vec::new();
    image::RgbaImage::from_pixel(w,h,image::Rgba([239,5,77,255])).write_to(&mut Cursor::new(&mut bytes),image::ImageFormat::Png).unwrap();
    bytes
}
fn encode_gif(edge:u32,frames:usize)->Vec<u8>{
    let mut bytes=vec![];
    {
        let mut gif=image::codecs::gif::GifEncoder::new(&mut bytes);
        gif.encode_frames((0..frames).map(|i| {
            let v=(i as u8).wrapping_mul(73);
            Frame::from_parts(image::RgbaImage::from_pixel(edge,edge,image::Rgba([v,255-v,v/2,255])),0,0,Delay::from_numer_denom_ms(10+(i as u32)%4*10,1))
        })).unwrap();
    }
    bytes
}
fn with_comment(base:&[u8],n:usize,last:u8)->Vec<u8>{
    assert_eq!(base.last(),Some(&0x3b));
    let mut bytes=base[..base.len()-1].to_vec();
    // Legal GIF comment extension with the only difference late in input.
    bytes.extend([0x21,0xfe]);
    let mut remain=n;
    while remain>0 {
        let count=remain.min(255);
        bytes.push(count as u8);
        let start=bytes.len();bytes.resize(start+count,b'x');
        remain-=count;
        if remain==0 {*bytes.last_mut().unwrap()=last;}
    }
    bytes.extend([0,0x3b]);
    bytes
}
fn with_exact_comment(base:&[u8],target:usize,last:u8)->Vec<u8>{
    assert_eq!(base.last(),Some(&0x3b));
    let extra=target-base.len()-3;
    let blocks=extra.div_ceil(256);
    let mut payload=extra-blocks;
    let mut bytes=base[..base.len()-1].to_vec();
    bytes.extend([0x21,0xfe]);
    for i in 0..blocks {
        // Leave at least one byte for each subsequent sub-block.
        let count=(payload-(blocks-i-1)).min(255);
        assert!(count>0);
        bytes.push(count as u8);
        bytes.resize(bytes.len()+count,b'x');
        payload-=count;
    }
    assert_eq!(payload,0);
    *bytes.last_mut().unwrap()=last;
    bytes.extend([0,0x3b]);
    assert_eq!(bytes.len(),target);
    bytes
}
fn repeated(name:&str,bytes:&[u8],n:usize)->Vec<Input>{
    (0..n).map(|_| Input{name:name.into(),bytes:bytes.to_vec()}).collect()
}
fn distinct(name:&str,bytes:&[u8],n:usize)->Vec<Input>{
    (0..n).map(|i| Input{name:format!("{i}-{name}"),bytes:bytes.to_vec()}).collect()
}
fn inputs()->Vec<(&'static str,Vec<Input>,usize,usize)>{
    let png=encode_png(512,256);
    let small=encode_png(16,16);
    // 180²×128=4,147,200 pixels, below the exact animated cap.
    let gif=encode_gif(180,128);
    let short_gif=encode_gif(16,2);
    let late=(0..4).map(|i|Input{name:"late.gif".into(),bytes:with_comment(&short_gif,900_000,i)}).collect();
    let mut length=repeated("short.gif",&short_gif,2);
    length[1].bytes=with_comment(&short_gif,2,b'k');
    let cap=64*1024;
    let padded=|name:&str,base:&[u8],size:usize,count:usize,equal:bool| {
        (0..count).map(|i|Input{name:name.into(),bytes:with_exact_comment(base,size,if equal {b'k'} else {i as u8})}).collect()
    };
    vec![
        ("gif4-same",repeated("large.gif",&gif,4),128,1),
        ("gif2-same",repeated("large.gif",&gif,2),128,1),
        ("gif1",repeated("large.gif",&gif,1),256,1),
        ("gif4-different",distinct("large.gif",&gif,4),128,1),
        ("png4-same",repeated("red.png",&png,4),4096,8),
        ("png4-different",distinct("red.png",&png,4),4096,8),
        ("small1",repeated("small.png",&small,1),65536,4096),
        ("small4-different",distinct("small.png",&small,4),16384,1024),
        ("same-name-different-length",length,65536,4096),
        ("same-name-late-different-large-source",late,16,32),
        ("small-cap-same",padded("near.gif",&short_gif,cap,4,true),128,128),
        ("small-cap-late-different",padded("near.gif",&short_gif,cap,4,false),128,128),
        ("large-cap-same",padded("near.gif",&gif,cap,4,true),128,1),
        ("large-cap-late-different",padded("near.gif",&gif,cap,4,false),128,1),
        ("large-over-cap-same",padded("near.gif",&gif,cap+1,2,true),128,1),
        ("large-over-cap-late-different",padded("near.gif",&gif,cap+1,2,false),128,1),
    ]
}
fn prepared(input:&[Input])->Vec<Prepared>{
    input.iter().map(|i|prepare(i.name.clone(),i.bytes.clone()).unwrap()).collect()
}
fn build<S:State>(input:Vec<Prepared>,decode:bool)->S {
    let mut s=S::default();
    for p in input {s.add(p).unwrap();}
    if decode {for i in 0..s.len(){s.run(i);}}
    s
}
#[derive(Debug,Eq,PartialEq)]struct Retained {encoded_bytes:usize,bitmap_bytes:usize,bitmap_count:usize,logical_bitmap_bytes:usize,logical_source_bytes:usize}
fn retained<S:State>(s:&S)->Retained {
    let(mut sources,mut bitmaps)=([0usize;4],[0usize;4]);
    let mut r=Retained{encoded_bytes:0,bitmap_bytes:0,bitmap_count:0,logical_bitmap_bytes:0,logical_source_bytes:0};
    for i in 0..s.len() {
        let row=s.row(i); let addr=Arc::as_ptr(row.bytes) as usize;
        r.logical_source_bytes+=row.bytes.len();
        if !sources[..i].contains(&addr){r.encoded_bytes+=row.bytes.len();}
        sources[i]=addr;
        if let Some(Some(b))=row.cell.get(){
            let image=b.image(); let bytes=(0..image.frame_count()).map(|i|image.as_bytes(i).unwrap().len()).sum::<usize>();
            let addr=Arc::as_ptr(b) as usize;
            r.logical_bitmap_bytes+=bytes;
            if !bitmaps[..i].contains(&addr){r.bitmap_bytes+=bytes;r.bitmap_count+=1;}
            bitmaps[i]=addr;
        }
    }r
}
fn compare(a:&Old,b:&New){
    assert_eq!(a.len(),b.len());assert_eq!(a.budget(),b.budget());
    for i in 0..a.len(){
        let arow=a.row(i);let brow=b.row(i);
        assert_eq!((arow.name,arow.bytes.as_slice(),arow.aspect),(brow.name,brow.bytes.as_slice(),brow.aspect));
        for j in 0..i {
            let a2=a.row(j);let b2=b.row(j);
            assert_ne!(arow.id,a2.id);assert_ne!(brow.id,b2.id);
            assert!(!Rc::ptr_eq(arow.cell,a2.cell)&&!Rc::ptr_eq(brow.cell,b2.cell));
            assert!(!Arc::ptr_eq(arow.bytes,a2.bytes)&&!Arc::ptr_eq(brow.bytes,b2.bytes));
        }
        match(arow.cell.get(),brow.cell.get()){
            (None,None)|(Some(None),Some(None))=>{},
            (Some(Some(a)),Some(Some(b)))=>{
                let(a,b)=(a.image(),b.image());
                assert_eq!(a.frame_count(),b.frame_count());
                for i in 0..a.frame_count(){
                    assert_eq!(a.dimensions(i),b.dimensions(i));
                    assert_eq!(a.delay(i),b.delay(i));
                    assert_eq!(a.as_bytes(i),b.as_bytes(i));
                }
            }
            _=>panic!("preview completion/error differs")
        }
    }
    let(a,b)=(retained(a),retained(b));
    assert_eq!(a.encoded_bytes,b.encoded_bytes);
    assert_eq!(a.logical_source_bytes,b.logical_source_bytes);
    assert_eq!(a.logical_bitmap_bytes,b.logical_bitmap_bytes);
}
fn parity(cases:&[(&str,Vec<Input>,usize,usize)]) {
    for(label,input,_,_) in cases {
        assert!(input.iter().map(|i|i.bytes.len()).sum::<usize>()<=MAX_IMAGE_BYTES);
        let mut a=build::<Old>(prepared(input),false);
        let mut b=build::<New>(prepared(input),false);
        for (i,source) in input.iter().enumerate(){
            assert!(!a.has_predecessor(i));
            let expect=source.bytes.len()<=64*1024 && input[..i].iter().any(|x|x.name==source.name&&x.bytes.len()==source.bytes.len());
            assert_eq!(b.has_predecessor(i),expect,"{label} receipt cardinality");
        }
        for i in 0..a.len(){a.run(i);b.run(i);}
        compare(&a,&b);
        for i in 0..a.len() { assert!(a.row(i).cell.get().unwrap().is_some(),"{label} invalid generated file"); }
        assert_eq!(a.attempts(),input.len());
        let expected=if matches!(*label,"gif4-same"|"gif2-same"|"large-cap-same"){1}else{input.len()};
        assert_eq!(b.attempts(),expected);
        let (ar,br)=(retained(&a),retained(&b));
        if *label=="gif4-same"{assert_eq!(br.bitmap_bytes,180*180*128*4);assert_eq!(ar.bitmap_bytes,br.bitmap_bytes*4);}
        println!("PARITY,{label},attempts={},{}; retained={ar:?},{br:?}",a.attempts(),b.attempts());
    }
    // Large pending/out-of-order and removed predecessors must fall back
    // even though an ordered completion would share.
    let same=&cases.iter().find(|x|x.0=="gif2-same").unwrap().1;
    let mut a=build::<Old>(prepared(same),false);
    let mut b=build::<New>(prepared(same),false);
    a.run(1);b.run(1);a.run(0);b.run(0);
    compare(&a,&b);assert_eq!(b.attempts(),2);
    let mut a=build::<Old>(prepared(same),false);
    let mut b=build::<New>(prepared(same),false);
    a.remove(0);b.remove(0);
    assert!(!a.source_live(0)&&!b.source_live(0));
    a.run(0);b.run(0);a.run(1);b.run(1);
    compare(&a,&b);assert_eq!((a.attempts(),b.attempts()),(1,1));
    let mut a=Old::default();let mut b=New::default();
    let broken=b"\x89PNG\r\n\x1a\n";
    for (i,p) in repeated("broken.png",broken,2).iter().enumerate(){
        a.add(prepare(p.name.clone(),p.bytes.clone()).unwrap()).unwrap();
        b.add(prepare(p.name.clone(),p.bytes.clone()).unwrap()).unwrap();
        a.run(i);b.run(i);
    }
    compare(&a,&b);assert_eq!(b.attempts(),2);
    assert!(b.row(1).cell.get().unwrap().is_none());
    let mut a=Old::default();let mut b=New::default();
    for (i,p) in same.iter().enumerate() {
        a.add(prepare(p.name.clone(),p.bytes.clone()).unwrap()).unwrap();
        b.add(prepare(p.name.clone(),p.bytes.clone()).unwrap()).unwrap();
        a.run(i);b.run(i);
    }
    compare(&a,&b);
    assert_eq!(b.attempts(),1);
    assert!(Arc::ptr_eq(b.row(0).cell.get().unwrap().as_ref().unwrap(),b.row(1).cell.get().unwrap().as_ref().unwrap()));
    // Nearest metadata candidate B differs from A. A later A may not
    // scan the earlier exact source; both old and new decode independently.
    let near=&cases.iter().find(|x|x.0=="large-cap-late-different").unwrap().1;
    let miss=[near[0].clone(),near[1].clone(),near[0].clone()];
    let a=build::<Old>(prepared(&miss),true);
    let b=build::<New>(prepared(&miss),true);
    compare(&a,&b);assert_eq!(b.attempts(),3);
    let mut bytes=broken.to_vec();bytes.resize(MAX_IMAGE_BYTES/MAX_INPUT_IMAGES,0);
    let input=repeated("large.png",&bytes,4);
    let mut a=build::<Old>(prepared(&input),false);
    let mut b=build::<New>(prepared(&input),false);
    compare(&a,&b);assert_eq!(a.budget(),(0,0));
    let too_many=||prepare("other.png".into(),broken.to_vec()).unwrap();
    assert_eq!(a.add(too_many()).unwrap_err(),b.add(too_many()).unwrap_err());
    a.remove(0);b.remove(0);bytes.push(0);
    let too_big=||prepare("large.png".into(),bytes.clone()).unwrap();
    assert_eq!(a.add(too_big()).unwrap_err(),b.add(too_big()).unwrap_err());
    println!("PARITY,order,removed-source,failed,completed,nearest-only,literal budget/errors OK");
}
fn digest<S:State>(s:&S)->usize {
    let mut d=s.budget().0+s.budget().1;
    for i in 0..s.len(){
        let row=s.row(i);d+=row.bytes.len()+row.name.len();
        if let Some(Some(b))=row.cell.get(){d+=b.image().frame_count();}
    } d
}
fn sched()->u64{std::fs::read_to_string("/proc/thread-self/schedstat").unwrap().split_whitespace().next().unwrap().parse().unwrap()}
fn timed<S:State>(n:usize,input:&[Input],decode:bool)->(u64,u128,usize){
    let batches=(0..n).map(|_|prepared(input)).collect::<Vec<_>>();
    let start=sched();let wall=Instant::now();let mut d=0;
    for p in batches {
        let s=build::<S>(p,decode);
        d+=black_box(digest(black_box(&s)));
    }
    let ns=wall.elapsed().as_nanos();
    (sched()-start,ns,black_box(d))
}
#[cfg(count_alloc)]
fn count<S:State>(input:&[Input],decode:bool)->([u64;3],[u64;3],Retained,usize,usize){
    let p=prepared(input);
    let before=allocation::snapshot();
    let s=build::<S>(p,decode);let d=black_box(digest(black_box(&s)));
    let retained=retained(&s);let active=allocation::delta(before);
    let attempts=s.attempts();drop(s);
    let total=allocation::delta(before);
    (active,total,retained,d,attempts)
}
fn memory_values()->(Option<u64>,Option<u64>){
    fn read(path:&str,name:&str)->Option<u64>{
        let contents=std::fs::read_to_string(path).ok()?;
        contents.lines().find_map(|line|line.strip_prefix(name)?.split_whitespace().next()?.parse().ok())
    }
    (read("/proc/self/smaps_rollup","Pss_Anon:"),read("/proc/self/status","VmHWM:"))
}
fn memory<S:State>(){
    let gif=encode_gif(180,128);
    let input=repeated("large.gif",&gif,4);
    let p=prepared(&input);drop(input);drop(gif);
    let before=memory_values();
    let s=build::<S>(p,true);
    let active=memory_values();
    let retained=retained(black_box(&s));
    println!("MEMORY,before_pss_anon_hwm_kib={before:?},active_pss_anon_hwm_kib={active:?},{retained:?},decodes={},digest={}",s.attempts(),digest(&s));
    drop(s);
    println!("MEMORY,after_drop_pss_anon_hwm_kib={:?}",memory_values());
}
fn main(){
    let cmd=std::env::args().nth(1).unwrap_or("parity".to_owned());
    if cmd=="memory"{
        match std::env::args().nth(2).as_deref(){Some("old")=>memory::<Old>(),Some("new")=>memory::<New>(),_=>panic!("memory old|new")}
        return;
    }
    let cases=inputs();
    if cmd=="parity"{parity(&cases);return;}
    assert_eq!(cmd,"bench");
    for (label,input,admission,decode) in &cases{
        for (phase,n,load) in [("admit",*admission,false),("preview",*decode,true)]{
            #[cfg(count_alloc)] {
                let(a,b)=(count::<Old>(input,load),count::<New>(input,load));
                assert_eq!(a.3,b.3);
                println!("COUNT,{label},{phase},{},{},{},{},{},{},{},{},{},{},{},{},logical_source={},old_raster={},new_raster={},attempts={},{}",a.0[0],a.0[1],a.0[2],b.0[0],b.0[1],b.0[2],a.1[0],a.1[1],a.1[2],b.1[0],b.1[1],b.1[2],a.2.logical_source_bytes,a.2.bitmap_bytes,b.2.bitmap_bytes,a.4,b.4);
            }
            #[cfg(not(count_alloc))] {
                // Warm both phase implementations. Alternate ABA/BAA; compare
                // each candidate against two nearest controls.
                assert_eq!(timed::<Old>(1,input,load).2,timed::<New>(1,input,load).2);
                for pair in 0..9 {
                    let(a,b,a2)=if pair%2==0 {
                        (timed::<Old>(n,input,load),timed::<New>(n,input,load),timed::<Old>(n,input,load))
                    }else {
                        let b=timed::<New>(n,input,load);
                        let a=timed::<Old>(n,input,load);
                        let a2=timed::<Old>(n,input,load);
                        (a,b,a2)
                    };
                    assert_eq!(a.2,b.2);assert_eq!(a.2,a2.2);
                    println!("TIME,{label},{phase},{pair},{n},{},{},{},{},{},{},{}",a.0,b.0,a2.0,a.1,b.1,a2.1,a.2);
                }
            }
        }
    }
}
