use std::{sync::Arc,ops::Deref};
pub struct Upload{pub name:String,pub bytes:Vec<u8>}
pub enum SendText{Owned(String),Shared(Arc<String>)}
impl SendText{pub(crate) fn as_str(&self)->&str{match self{Self::Owned(text)=>text,Self::Shared(text)=>text}}}
impl Deref for SendText{type Target=str;fn deref(&self)->&str{self.as_str()}}
