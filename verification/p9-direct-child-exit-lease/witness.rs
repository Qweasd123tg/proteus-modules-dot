// Linux-only fixture of direct-child file lifetime. No product command is run.
use std::{
    env, fs::{self, File, TryLockError}, io, path::Path,
    process::{Child, Command, Stdio}, thread,
    time::{Duration, Instant},
};

fn flag(root: &Path, name: &str, kind: &str) -> std::path::PathBuf {
    root.join(format!("{name}-{kind}"))
}
fn mark(root: &Path, name: &str, kind: &str) -> io::Result<()> {
    fs::write(flag(root, name, kind), [])
}
fn wait_flag(root: &Path, name: &str, kind: &str) -> io::Result<()> {
    let end = Instant::now() + Duration::from_secs(8);
    while !flag(root, name, kind).is_file() {
        if Instant::now() >= end {
            return Err(io::Error::other(format!("timeout: {name}-{kind}")));
        }
        thread::sleep(Duration::from_millis(5));
    }
    Ok(())
}

fn worker(root: &Path, name: &str) -> io::Result<()> {
    // Send no output: leaving or closing a protocol stream is not child exit.
    mark(root, name, "worker-entered")?;
    wait_flag(root, name, "read")?;
    let got = fs::read("payload.txt")?; // cwd captured once by the holder.
    fs::write(flag(root, name, "payload"), got)?;
    wait_flag(root, name, "exit")?;
    mark(root, name, "worker-ending")
}

struct OwnedChild {
    child: Child,
    lease: File,
}
impl OwnedChild {
    fn begin_reap(self, root: &Path, name: &str) -> io::Result<()> {
        let root = root.to_path_buf();
        let name = name.to_owned();
        let OwnedChild { mut child, lease } = self;
        let reaper = thread::spawn(move || -> io::Result<()> {
            mark(&root, &name, "waiting")?;
            let status = child.wait()?;
            if !status.success() {
                return Err(io::Error::other("synthetic child failed"));
            }
            // Only a proved OS exit clears the marker and releases the lease.
            fs::remove_file(root.join("generation").join(format!("intent-{name}")))?;
            drop(lease);
            mark(&root, &name, "reaped")
        });
        reaper.join().map_err(|_| io::Error::other("synthetic reaper panic"))?
    }
}

fn hold(root: &Path, name: &str) -> io::Result<()> {
    let dir = root.join("generation");
    let lease = File::open(dir.join("lease"))?;
    lease.lock_shared()?;
    File::create_new(dir.join(format!("intent-{name}")))?;
    mark(root, name, "claimed")?;
    wait_flag(root, name, "spawn")?;
    let child = Command::new(env::current_exe()?)
        .args(["worker",root.to_str().unwrap(),name])
        .current_dir(&dir)
        .stdin(Stdio::null()).stdout(Stdio::null())
        .spawn()?;
    let owner = OwnedChild { child, lease };
    owner.begin_reap(root, name)
}

fn collectible(root: &Path) -> io::Result<&'static str> {
    let dir = root.join("generation");
    // Collector checks the explicit retirement marker; unselected stages
    // are not sweep candidates. Real writer/rollback needs one root lock.
    if !dir.join("retired").is_file() { return Ok("not-retired"); }
    let lock = File::open(dir.join("lease"))?;
    match lock.try_lock() {
        Ok(()) => {
            for row in fs::read_dir(&dir)? {
                if row?.file_name().to_string_lossy().starts_with("intent-") {
                    return Ok("unconfirmed-exit");
                }
            }
            Ok("eligible")
        }
        Err(TryLockError::WouldBlock) => Ok("leased"),
        Err(TryLockError::Error(e)) => Err(e),
    }
}

fn main() -> io::Result<()> {
    let args: Vec<_> = env::args().collect();
    let root = Path::new(&args[2]);
    assert!(root.is_absolute());
    match args[1].as_str() {
        "hold" => hold(root, &args[3]),
        "worker" => worker(root, &args[3]),
        "collect" => { println!("{}", collectible(root)?); Ok(()) }
        _ => Err(io::Error::other("unknown fixture command")),
    }
}
