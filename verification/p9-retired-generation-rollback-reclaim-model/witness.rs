// Independent one-slot Linux design witness. Not production Desktop code.
use std::{
    collections::BTreeSet,
    env,
    fs::{self, File, OpenOptions, TryLockError},
    io::{self, Write},
    path::{Path, PathBuf},
    thread,
    time::{Duration, Instant},
};

#[derive(Debug, PartialEq, Eq)]
struct State {
    epoch: u64,
    active: String,
    undo: Option<String>,
    retired: BTreeSet<String>,
}

fn bad(msg: &str) -> io::Error {
    io::Error::other(msg)
}
fn valid_id(id: &str) -> bool {
    !id.is_empty() && id.len() <= 32 && id.bytes().all(|b| b.is_ascii_alphanumeric())
}
impl State {
    fn read(root: &Path) -> io::Result<Self> {
        let data = fs::read_to_string(root.join("selection"))?;
        let mut f = data.split_whitespace();
        let mut next = || f.next().ok_or_else(|| bad("incomplete state"));
        let epoch: u64 = next()?.parse().map_err(|_| bad("invalid epoch"))?;
        let active = next()?.to_owned();
        let undo = match next()? {
            "-" => None,
            id => Some(id.to_owned()),
        };
        let retired = match next()? {
            "-" => BTreeSet::new(),
            ids => ids.split(',').map(str::to_owned).collect(),
        };
        if f.next().is_some()
            || !valid_id(&active)
            || undo
                .as_ref()
                .is_some_and(|id| !valid_id(id) || id == &active)
            || retired
                .iter()
                .any(|id| !valid_id(id) || id == &active || Some(id) == undo.as_ref())
        {
            return Err(bad("overlapping or invalid selection state"));
        }
        Ok(Self {
            epoch,
            active,
            undo,
            retired,
        })
    }
    fn put(&self, root: &Path) -> io::Result<()> {
        let retired = self
            .retired
            .iter()
            .map(String::as_str)
            .collect::<Vec<_>>()
            .join(",");
        let pending = root.join(format!("stage-selection-{}", std::process::id()));
        let mut out = OpenOptions::new()
            .create_new(true)
            .write(true)
            .open(&pending)?;
        writeln!(
            out,
            "{} {} {} {}",
            self.epoch,
            self.active,
            self.undo.as_deref().unwrap_or("-"),
            if retired.is_empty() { "-" } else { &retired }
        )?;
        drop(out);
        fs::rename(pending, root.join("selection"))
    }
    fn advance(&mut self) -> io::Result<()> {
        self.epoch = self
            .epoch
            .checked_add(1)
            .ok_or_else(|| bad("epoch exhausted"))?;
        Ok(())
    }
}

fn generation(root: &Path, id: &str) -> io::Result<PathBuf> {
    if !valid_id(id) {
        return Err(bad("invalid generation id"));
    }
    Ok(root.join("generations").join(id))
}

fn root_lock(root: &Path) -> io::Result<File> {
    // Fixed inode created by fixture manager, never renamed/unlinked by participants.
    let lock = File::open(root.join("authority"))?;
    lock.lock()?;
    Ok(lock)
}

fn wait(root: &Path, flag: &str) -> io::Result<()> {
    let until = Instant::now() + Duration::from_secs(8);
    while !root.join(flag).try_exists()? {
        if Instant::now() >= until {
            return Err(bad("barrier timed out"));
        }
        thread::sleep(Duration::from_millis(5));
    }
    Ok(())
}

fn mutate(root: &Path, op: &str, expected: u64, held_gate: bool) -> io::Result<&'static str> {
    let _lock = root_lock(root)?;
    if held_gate {
        File::create_new(root.join("critical-section"))?;
        wait(root, "release-owner")?;
    }
    let mut row = State::read(root)?;
    if row.epoch != expected {
        return Ok("stale");
    }
    let Some(undo) = row.undo.take() else {
        return Ok("no-undo");
    };
    match op {
        "rollback" => {
            if !generation(root, &undo)?.is_dir() {
                return Ok("missing-undo");
            }
            let old = std::mem::replace(&mut row.active, undo);
            row.retired.insert(old);
        }
        "finalize" => {
            row.retired.insert(undo);
        }
        _ => return Err(bad("bad mutation")),
    }
    row.advance()?;
    row.put(root)?;
    Ok(op_result(op))
}
fn op_result(op: &str) -> &'static str {
    if op == "rollback" {
        "rolled-back"
    } else {
        "finalized"
    }
}

fn collect(root: &Path, id: &str) -> io::Result<&'static str> {
    let _root = root_lock(root)?;
    let row = State::read(root)?;
    if id == row.active || Some(id) == row.undo.as_deref() {
        return Ok("protected");
    }
    if !row.retired.contains(id) {
        return Ok("not-retired");
    }
    let dir = generation(root, id)?;
    if !dir.try_exists()? {
        return Ok("already-detached");
    }
    let lease = File::open(dir.join(".lease"))?;
    match lease.try_lock() {
        Ok(()) => {}
        Err(TryLockError::WouldBlock) => return Ok("leased"),
        Err(TryLockError::Error(e)) => return Err(e),
    }
    for child in fs::read_dir(&dir)? {
        if child?.file_name().to_string_lossy().starts_with(".launch-") {
            return Ok("unconfirmed-exit");
        }
    }
    // Detach under BOTH locks. Deletion only after ownership of quarantine;
    // a crash immediately after detachment leaves intact payload for later cleanup.
    let quarantine = root.join("quarantine").join(id);
    if quarantine.try_exists()? {
        return Err(bad("quarantine already occupied"));
    }
    fs::rename(dir, quarantine)?;
    Ok("quarantined")
}

fn publish(root: &Path, id: &str, expected: u64) -> io::Result<&'static str> {
    let _lock = root_lock(root)?;
    let mut row = State::read(root)?;
    if row.epoch != expected {
        return Ok("stale");
    }
    if row.undo.is_some()
        || row.active == id
        || row.retired.contains(id)
        || !generation(root, id)?.is_dir()
    {
        return Ok("not-publishable");
    }
    row.undo = Some(std::mem::replace(&mut row.active, id.to_owned()));
    row.advance()?;
    row.put(root)?;
    Ok("published")
}

fn main() -> io::Result<()> {
    let args: Vec<_> = env::args().collect();
    let root = Path::new(&args[2]);
    assert!(root.is_absolute());
    let answer = match args[1].as_str() {
        "rollback" | "finalize" => {
            if args.get(4).is_some_and(|x| x == "announce") {
                File::create_new(root.join("contender"))?;
            }
            mutate(
                root,
                &args[1],
                args[3].parse().map_err(|_| bad("bad epoch"))?,
                args.get(4).is_some_and(|x| x == "hold"),
            )?
        }
        "publish" => publish(
            root,
            &args[3],
            args[4].parse().map_err(|_| bad("bad epoch"))?,
        )?,
        "collect" => {
            if args.get(4).is_some_and(|x| x == "announce") {
                File::create_new(root.join("collector"))?;
            }
            collect(root, &args[3])?
        }
        _ => return Err(bad("bad operation")),
    };
    println!("{answer}");
    Ok(())
}
