use std::sync::{Arc,Weak};
use gpui_shared_string::SharedString;
use proteus_contracts::app_protocol::AppPendingRequests;
const PREVIEW_LINES:usize=24;
const PREVIEW_CHARS:usize=6_000;
const CACHED_BODY_MIN:usize=64*1024;
#[derive(Clone)]
pub struct Presentation {
    pub full: SharedString,
    pub preview: SharedString,
}
pub struct Cache {
    pending: Weak<AppPendingRequests>,
    ix: usize,
    body: Presentation,
}
impl Cache {
    pub fn new(pending:&Arc<AppPendingRequests>,ix:usize,text:&str)->Self {
        let preview=crate::format::clip_block(text,PREVIEW_LINES,PREVIEW_CHARS).into();
        let full=text.into();
        Self {
            pending:Arc::downgrade(pending), ix, body:Presentation { full,preview },
        }
    }
    pub fn matches(&self,pending:&Arc<AppPendingRequests>,ix:usize)->bool {
        self.ix==ix && self.pending.upgrade().is_some_and(|old|Arc::ptr_eq(&old,pending))
    }
    pub fn body(&self)->Presentation { self.body.clone() }
}
