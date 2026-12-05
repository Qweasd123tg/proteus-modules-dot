// This isolated Linux witness tests the neutral owner guard, not a session migration.
use record_store::{SlotWriterLease, ownership_path};
use std::{fs::{self, File, OpenOptions}, os::fd::RawFd, path::{Path, PathBuf}};
unsafe extern "C" {
    fn fork() -> i32;
    fn waitpid(pid: i32, status: *mut i32, options: i32) -> i32;
    fn pipe(fds: *mut RawFd) -> i32;
    fn read(fd: RawFd, dst: *mut u8, size: usize) -> isize;
    fn write(fd: RawFd, src: *const u8, size: usize) -> isize;
    fn close(fd: RawFd) -> i32;
    fn _exit(code: i32) -> !;
}
fn try_lock(p: &Path) -> Result<(), std::fs::TryLockError> {
    let contender=OpenOptions::new().read(true).write(true).open(p).unwrap();
    contender.try_lock()
}
fn expect_busy(p: &Path) {
    assert!(matches!(try_lock(p),Err(std::fs::TryLockError::WouldBlock)));
}
fn reap(pid:i32) {
    let mut status=0;
    assert_eq!(unsafe {waitpid(pid,&mut status,0)},pid);
    assert_eq!(status,0);
}
fn channel()->[RawFd;2] {
    let mut fds=[0;2];
    assert_eq!(unsafe {pipe(fds.as_mut_ptr())},0);
    fds
}
fn main() {
    let d=PathBuf::from(std::env::args_os().nth(1).expect("fresh directory"));
    fs::create_dir(&d).unwrap();
    let slot=d.join("slot");
    let path=ownership_path(&slot).unwrap();
    let first=SlotWriterLease::acquire_slot(&slot).unwrap();
    let metadata=fs::read(&path).unwrap();
    assert_eq!(metadata,format!("pid={}\n",std::process::id()).as_bytes());
    expect_busy(&path);
    let child=unsafe{fork()};
    if child==0 {
        // Drop the inherited descriptor; must not unlock the still-live owner's file.
        drop(first);
        unsafe{_exit(0)};
    }
    assert!(child>0);
    reap(child);
    expect_busy(&path);
    assert_eq!(fs::read(&path).unwrap(),metadata);
    drop(first);
    try_lock(&path).unwrap();

    let lease=SlotWriterLease::acquire_slot(&slot).unwrap();
    let fds=channel();
    let inherited=unsafe{fork()};
    if inherited==0 {
        unsafe {
            let _=close(fds[1]);
            let mut byte=0;
            let n=read(fds[0],&mut byte,1);
            let _=close(fds[0]);
            // Prevent a compiler from dropping the inherited file until the signal.
            drop(lease);
            _exit(if n==1 && byte==b'x' {0} else {1});
        }
    }
    assert!(inherited>0);
    unsafe{let _=close(fds[0]);}
    expect_busy(&path);
    // Parent explicit release works even though the child still holds a duplicate.
    drop(lease);
    let unlocked=try_lock(&path).is_ok();
    unsafe{
        let n=write(fds[1],b"x".as_ptr(),1);
        let _=close(fds[1]);
        assert_eq!(n,1);
    }
    reap(inherited);
    assert!(unlocked);
    File::open(&path).unwrap();
    println!("fork child Drop did not unlock parent; parent Drop unlocked despite inherited descriptor");
}
