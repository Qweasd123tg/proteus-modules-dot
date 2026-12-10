use std::{alloc::{GlobalAlloc, Layout, System}, sync::atomic::{AtomicBool, AtomicUsize, Ordering::Relaxed}};
struct A;
#[global_allocator] static ALLOC:A=A;
static ON:AtomicBool=AtomicBool::new(false);
static N:AtomicUsize=AtomicUsize::new(0);
static B:AtomicUsize=AtomicUsize::new(0);
unsafe impl GlobalAlloc for A{
 unsafe fn alloc(&self,l:Layout)->*mut u8 {if ON.load(Relaxed) {N.fetch_add(1,Relaxed);B.fetch_add(l.size(),Relaxed);} unsafe{System.alloc(l)} }
 unsafe fn realloc(&self,p:*mut u8,l:Layout,n:usize)->*mut u8 {if ON.load(Relaxed) {N.fetch_add(1,Relaxed);B.fetch_add(n,Relaxed);} unsafe{System.realloc(p,l,n)}}
 unsafe fn dealloc(&self,p:*mut u8,l:Layout){unsafe{System.dealloc(p,l)}}
}
fn run<T:serde::Serialize>(f:impl FnOnce()->T)->(usize,usize,Vec<u8>){
 N.store(0,Relaxed);B.store(0,Relaxed);ON.store(true,Relaxed);let rows=f();ON.store(false,Relaxed);
 (N.load(Relaxed),B.load(Relaxed),serde_json::to_vec(&rows).unwrap())
}
fn compare(label:&str, a:(usize,usize,Vec<u8>), b:(usize,usize,Vec<u8>)){
 assert_eq!(a.2,b.2);println!("{label}: calls {} -> {}; requested bytes {} -> {}; identical JSON bytes {}",a.0,b.0,a.1,b.1,a.2.len());
}
fn main(){
 let names:Vec<_>=(0..1000).map(|i|format!("Candidate_{i:04}_Ж🦀-ordinary-file.rs")).collect();
 let paths:Vec<_>=names[..200].iter().map(|n|format!("src/module/{n}")).collect();
 for rel in ["","src/module","src/./module/"] {
  compare(rel,run(||old::listing(rel,&names)),run(||new::listing(rel,&names)));
 }
 compare("search matches",run(||old::search(&paths)),run(||new::search(&paths)));
}
mod old {
use std::path::Path;
use serde::{Serialize, Serializer, ser::SerializeStruct};
#[derive(Serialize)]
pub(super) struct WorkspaceEntry {
    name: String,
    path: String,
    kind: &'static str,
}


pub fn listing(relative: &str, names: &[String]) -> Vec<WorkspaceEntry> {
    let mut entries = Vec::new();
    for name in names {
        let name = name.clone();
        let kind = "file";
        let path = Path::new(&relative)
            .join(&name)
            .into_os_string()
            .into_string()
            .unwrap_or_else(|path| path.to_string_lossy().into_owned());
        entries.push(WorkspaceEntry { name, path, kind });
    }
    entries
}
pub fn search(paths: &[String]) -> Vec<WorkspaceEntry> {
    let mut entries = Vec::new();
    for path in paths {
        let path = path.as_str();
        let directory = false;
        let name = path.rsplit('/').next().unwrap_or(path).to_owned();
        entries.push(WorkspaceEntry {
            name,
            path: path.to_owned(),
            kind: if directory { "directory" } else { "file" },
        });
    }
    entries
}
}
mod new {
use std::path::Path;
use serde::{Serialize, Serializer, ser::SerializeStruct};
pub(super) struct WorkspaceEntry {
    path: String,
    name_start: usize,
    kind: &'static str,
}

impl WorkspaceEntry {
    fn new(path: String, name_len: usize, kind: &'static str) -> Self {
        // Both producers supply the length of the final UTF-8 basename.
        let name_start = path.len() - name_len;
        Self {
            path,
            name_start,
            kind,
        }
    }

    fn name(&self) -> &str {
        &self.path[self.name_start..]
    }
}

impl Serialize for WorkspaceEntry {
    fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        let mut row = serializer.serialize_struct("WorkspaceEntry", 3)?;
        row.serialize_field("name", self.name())?;
        row.serialize_field("path", &self.path)?;
        row.serialize_field("kind", self.kind)?;
        row.end()
    }
}


pub fn listing(relative: &str, names: &[String]) -> Vec<WorkspaceEntry> {
    let mut entries = Vec::new();
    for name in names {
        let name = name.clone();
        let kind = "file";
        let name_len = name.len();
        let path = if relative.is_empty() {
            name
        } else {
            Path::new(&relative)
                .join(&name)
                .into_os_string()
                .into_string()
                .unwrap_or_else(|path| path.to_string_lossy().into_owned())
        };
        entries.push(WorkspaceEntry::new(path, name_len, kind));
    }
    entries
}
pub fn search(paths: &[String]) -> Vec<WorkspaceEntry> {
    let mut entries = Vec::new();
    for path in paths {
        let path = path.as_str();
        let directory = false;
        let name_len = path.rsplit('/').next().unwrap_or(path).len();
        entries.push(WorkspaceEntry::new(
            path.to_owned(),
            name_len,
            if directory { "directory" } else { "file" },
        ));
    }
    entries
}
}
