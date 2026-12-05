// Include this exact source as a small in-crate test for the sealed-jsonl lease.
use record_store::{ExistingSlotLock,SlotWriterLease,ownership_path};
use std::{fs::{self,OpenOptions},path::PathBuf};
fn main() {
    let root=PathBuf::from(std::env::args_os().nth(1).unwrap());
    fs::create_dir(&root).unwrap();
    let slot=root.join("slot");
    let named=ownership_path(&slot).unwrap();
    assert!(ExistingSlotLock::take(&slot,false).is_err());
    assert!(!named.exists(),"read-only acquisition created a lock");
    let writer=SlotWriterLease::acquire_slot(&slot).unwrap();
    let exact=fs::read(&named).unwrap();
    assert!(ExistingSlotLock::take(&slot,false).is_err());
    assert!(ExistingSlotLock::take(&slot,true).is_err());
    assert_eq!(fs::read(&named).unwrap(),exact);
    drop(writer);
    let first=ExistingSlotLock::take(&slot,false).unwrap();
    let second=ExistingSlotLock::take(&slot,false).unwrap();
    first.check_named(&named).unwrap();
    second.check_named(&named).unwrap();
    assert!(ExistingSlotLock::take(&slot,true).is_err());
    assert!(SlotWriterLease::acquire_slot(&slot).is_err());
    drop(second);
    assert!(ExistingSlotLock::take(&slot,true).is_err());
    drop(first);
    let last=ExistingSlotLock::take(&slot,true).unwrap();
    last.check_named(&named).unwrap();
    assert!(ExistingSlotLock::take(&slot,false).is_err());
    drop(last);
    OpenOptions::new().read(true).write(true).open(&named).unwrap().try_lock().unwrap();
    assert_eq!(fs::read(&named).unwrap(),exact);
    println!("reader of existing lock creates no file, shared peers coexist, exclusive contention and no diagnostic rewrite verified");
}
