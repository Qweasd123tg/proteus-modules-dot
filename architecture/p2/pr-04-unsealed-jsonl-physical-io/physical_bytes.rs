// Exact public neutral API. Driver supplies a fresh empty directory only.
use record_store::jsonl_frames::{append_complete_frame, complete_jsonl_offset, restore_offset};
use std::{fs::{self, File, OpenOptions}, io::Write, path::PathBuf};
fn main() {
    let dir = PathBuf::from(std::env::args_os().nth(1).expect("fresh path"));
    fs::create_dir(&dir).unwrap();
    let p = dir.join("opaque");
    restore_offset(&p, 0).unwrap();
    assert!(!p.exists());
    assert!(restore_offset(&p, 1).is_err());
    assert!(!p.exists());
    assert_eq!(append_complete_frame(&p, u64::MAX, b"x\n").unwrap_err().to_string(), "journal offset overflow");
    assert!(!p.exists());
    let first = b"opaque one, not json\n";
    let second = b"opaque two\n";
    let committed = append_complete_frame(&p, 0, first).unwrap();
    assert_eq!(committed, first.len() as u64);
    assert_eq!(fs::read(&p).unwrap(), first);
    let mut f = OpenOptions::new().append(true).open(&p).unwrap();
    f.write_all(b"incomplete").unwrap();
    f.sync_data().unwrap();
    drop(f);
    assert_eq!(complete_jsonl_offset(&mut File::open(&p).unwrap()).unwrap(), committed);
    assert_eq!(fs::read(&p).unwrap(), [first.as_slice(), b"incomplete"].concat());
    restore_offset(&p, committed).unwrap();
    assert_eq!(fs::read(&p).unwrap(), first);
    let end = append_complete_frame(&p, committed, second).unwrap();
    assert_eq!(end, (first.len() + second.len()) as u64);
    let want = [first.as_slice(), second.as_slice()].concat();
    assert_eq!(fs::read(&p).unwrap(), want);
    assert_eq!(restore_offset(&p, end + 1).unwrap_err().to_string(), "journal shortened below committed offset");
    assert_eq!(fs::read(&p).unwrap(), want);
    println!("neutral byte framing: absent, overflow, synced append, torn tail, restore, reopen, shortened refusal passed");
}
