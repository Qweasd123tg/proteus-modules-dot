use std::{fs::File,io::{self,Read},path::Path};
const MAX_EDIT_FILE_BYTES:u64=2*1024*1024;
mod tempfile {
    use std::{path::{Path,PathBuf},io,fs,sync::atomic::{AtomicUsize,Ordering}};
    static N:AtomicUsize=AtomicUsize::new(0);
    pub struct TempDir(PathBuf);
    impl TempDir {pub fn path(&self)->&Path{&self.0}}
    impl Drop for TempDir {fn drop(&mut self){let _=fs::remove_dir_all(&self.0);}}
    pub fn tempdir()->io::Result<TempDir>{
      let p=std::env::temp_dir().join(format!("bounded-edit-exact-{}-{}",std::process::id(),N.fetch_add(1,Ordering::Relaxed)));
      fs::create_dir(&p)?;Ok(TempDir(p))
    }
}
include!("snippet.rs");
