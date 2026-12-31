mod lru;
mod images {
    use gpui::*;
    use std::cell::RefCell;
    use std::collections::HashMap;
    use std::path::{Path,PathBuf};
    use std::rc::Rc;
    use std::sync::{Arc,Weak};
    mod cache {
        use super::*;
        use crate::lru::BitmapLru;
        pub(super) struct Bitmap(Arc<RenderImage>);
        impl Bitmap {
            pub fn new(image:Arc<RenderImage>,_:Option<&App>)->Arc<Self>{Arc::new(Self(image))}
            pub fn image(&self)->Arc<RenderImage>{self.0.clone()}
        }
        pub(super) type Cache=BitmapLru<Key,Arc<Bitmap>,{16*1024*1024},0>;
        impl Cache {
            pub(super) fn insert(&mut self,key:Key,preview:super::decode::Preview,owner:&Arc<()>,cx:Option<&App>)->Arc<Bitmap>{
                self.prune();
                if let Some(image)=self.get(&key,owner){return image;}
                self.insert_with(key,preview.pixels,0,owner,||{
                    assert!(preview.pixels<=16*1024*1024);
                    Bitmap::new(preview.image,cx)
                })
            }
        }
    }
    mod decode {
        use super::*;
        pub struct Preview {pub image:Arc<RenderImage>,pub pixels:u64}
        pub fn prepare(bytes:Vec<u8>,edge:u32)->anyhow::Result<Preview>{
            let decoded=image::load_from_memory(&bytes)?.thumbnail(edge,edge).into_rgba8();
            let (w,h)=decoded.dimensions();
            Ok(Preview{image:Arc::new(RenderImage::new(vec![image::Frame::new(decoded)])),pixels:u64::from(w)*u64::from(h)})
        }
    }
    include!("slot-source.rs");
    #[derive(Default)] struct Shared{cache:cache::Cache,queue:schedule::Queue}
    thread_local!{static SHARED:RefCell<Shared>=RefCell::default();}
    #[derive(Default)] struct SentImages{by_id:HashMap<String,Slot>}
    #[derive(Clone)] struct Api(u64);
    impl Api {fn new(_: &str,_:&str)->Self{static C:std::sync::atomic::AtomicU64=std::sync::atomic::AtomicU64::new(1);Self(C.fetch_add(1,std::sync::atomic::Ordering::Relaxed))}fn connection_id(&self)->u64{self.0}}
    struct Session(PathBuf);
    impl Session {fn new(dir:PathBuf)->Self{Self(dir)}fn dir(&self)->&Path{&self.0}}
    struct Chat {api:Option<Api>,session:Session,sent_images:SentImages}
    #[path="schedule.rs"] mod schedule;
}
