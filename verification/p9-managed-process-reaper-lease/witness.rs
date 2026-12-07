// Linux-only fixture of direct-child file lifetime. No product command is run.
mod launch_lease;
use launch_lease::LaunchLease;
use std::path::PathBuf;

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
    lease: LaunchLease,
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
            lease.confirmed_gone();
            mark(&root, &name, "reaped")
        });
        reaper.join().map_err(|_| io::Error::other("synthetic reaper panic"))?
    }
}

fn generation(root:&Path) -> PathBuf {
    root.join(".proteus-ui-generation-55555555-5555-4555-8555-555555555555")
}
fn pin(root:&Path) -> anyhow::Result<LaunchLease> {
    LaunchLease::acquire(&generation(root).join("fixture"),"fixture")?
        .ok_or_else(|| anyhow::anyhow!("not recognized as managed"))
}
fn hold(root: &Path, name: &str) -> anyhow::Result<()> {
    let dir = generation(root).join("fixture");
    let lease = pin(root)?;
    mark(root, name, "claimed")?;
    wait_flag(root, name, "spawn")?;
    let child = Command::new(env::current_exe()?)
        .args(["worker",root.to_str().unwrap(),name])
        .current_dir(&dir)
        .stdin(Stdio::null()).stdout(Stdio::null())
        .spawn()?;
    let owner = OwnedChild { child, lease };
    owner.begin_reap(root, name)?;
    Ok(())
}

fn collectible(root: &Path) -> io::Result<&'static str> {
    let dir = generation(root);
    // Collector checks the explicit retirement marker; unselected stages
    // are not sweep candidates. Real writer/rollback needs one root lock.
    if !dir.join("retired").is_file() { return Ok("not-retired"); }
    let lock = File::open(dir.join(".lease"))?;
    match lock.try_lock() {
        Ok(()) => {
            for row in fs::read_dir(&dir)? {
                if row?.file_name().to_string_lossy().starts_with(".launch-") {
                    return Ok("unconfirmed-exit");
                }
            }
            Ok("eligible")
        }
        Err(TryLockError::WouldBlock) => Ok("leased"),
        Err(TryLockError::Error(e)) => Err(e),
    }
}

fn main() -> anyhow::Result<()> {
    let args: Vec<_> = env::args().collect();
    let root = Path::new(&args[2]);
    assert!(root.is_absolute());
    match args[1].as_str() {
        "hold" => hold(root, &args[3]),
        "worker" => { worker(root, &args[3])?; Ok(()) },
        "collect" => { println!("{}", collectible(root)?); Ok(()) }
        "unconfirmed" => { drop(pin(root)?); Ok(()) },
        "spawn-error" => {
            let lease=pin(root)?;
            assert!(Command::new(root.join("absent-file")).spawn().is_err());
            lease.confirmed_gone();
            Ok(())
        },
        "validate" => {
            assert!(LaunchLease::acquire(&root.join("legacy/fixture"),"fixture")?.is_none());
            let dir=generation(root);
            let p=dir.join(".lease");
            fs::remove_file(&p)?;
            assert!(pin(root).is_err());
            std::os::unix::fs::symlink(root.join(".proteus-ui-generation.lock"),&p)?;
            assert!(pin(root).is_err());
            fs::remove_file(&p)?;
            File::create_new(p)?;
            Ok(())
        },
        _ => Err(io::Error::other("unknown fixture command").into()),
    }
}
