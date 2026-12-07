//! Experimental managed UI generations. Never point this at a live user's installation.
//! Only cooperating writers of this format are coordinated. No lease GC or power-loss guarantee.
use std::{
    fs,
    io::ErrorKind,
    os::unix::fs::symlink,
    path::{Path, PathBuf},
};

use super::manifest::{self, Manifest};
use crate::packages::Contents;
use anyhow::{Result, ensure};

const PREFIX: &str = ".proteus-ui-generation-";

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct Selected {
    slot: PathBuf,
    dir: PathBuf,
}
impl Selected {
    pub(crate) fn logical(&self) -> &Path {
        &self.slot
    }
    pub(crate) fn physical(&self) -> &Path {
        &self.dir
    }
    fn target(&self) -> &Path {
        self.dir.strip_prefix(self.slot.parent().unwrap()).unwrap()
    }
}

fn checked_slot(root: &Path, id: &str) -> Result<PathBuf> {
    ensure!(
        !id.is_empty()
            && id.len() <= 48
            && !id.starts_with('-')
            && id
                .bytes()
                .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'-'),
        "invalid id"
    );
    Ok(root.join(id))
}

/// Read the active pointer once. Do not start a worker from slot or resolve slot again.
pub(crate) fn select(root: &Path, id: &str) -> Result<Option<Selected>> {
    let slot = checked_slot(root, id)?;
    let target = match fs::read_link(&slot) {
        Ok(p) => p,
        Err(e) if e.kind() == ErrorKind::NotFound => return Ok(None),
        Err(e) => return Err(e.into()), // includes legacy real directories: not ours
    };
    let version = target
        .parent()
        .and_then(Path::to_str)
        .and_then(|s| s.strip_prefix(PREFIX))
        .and_then(|s| uuid::Uuid::parse_str(s).ok());
    let ver = version.ok_or_else(|| anyhow::anyhow!("invalid generation pointer"))?;
    let relative_parent = format!("{PREFIX}{ver}");
    ensure!(
        target.as_os_str() == Path::new(&relative_parent).join(id).as_os_str(),
        "invalid generation id or path"
    );
    let parent = root.join(relative_parent);
    let dir = parent.join(id);
    ensure!(
        fs::symlink_metadata(&parent)?.file_type().is_dir()
            && fs::symlink_metadata(&dir)?.file_type().is_dir(),
        "missing immutable generation"
    );
    Ok(Some(Selected { slot, dir }))
}

/// Keep the slot logical for inventory/removal; runtime metadata uses its captured physical path.
pub(crate) fn load(active: &Selected) -> Result<Manifest> {
    manifest::load(active.physical())
}

fn with_lock<T>(root: &Path, body: impl FnOnce() -> Result<T>) -> Result<T> {
    fs::create_dir_all(root)?;
    let lock = fs::OpenOptions::new()
        .create(true)
        .truncate(false)
        .read(true)
        .write(true)
        .open(root.join(".proteus-ui-generation.lock"))?;
    lock.lock()?;
    body() // Drop the open file (unlock) only after the closure finishes
}

fn match_current(root: &Path, id: &str, expected: Option<&Selected>) -> Result<()> {
    ensure!(
        select(root, id)?.as_ref() == expected,
        "stale package selection"
    );
    Ok(())
}

fn replace_pointer(slot: &Path, selected: &Selected, replace: bool) -> Result<()> {
    ensure!(slot == selected.logical(), "different package slot");
    if !replace {
        symlink(selected.target(), slot)?;
        return Ok(());
    }
    let temporary = slot.with_file_name(format!(".proteus-ui-switch-{}", uuid::Uuid::new_v4()));
    symlink(selected.target(), &temporary)?;
    let result = fs::rename(&temporary, slot);
    if result.is_err() {
        let _ = fs::remove_file(&temporary);
    }
    result?;
    Ok(())
}

pub(crate) fn publish(
    root: &Path,
    id: &str,
    files: &Contents,
    previous: Option<&Selected>,
) -> Result<Selected> {
    let slot = checked_slot(root, id)?;
    fs::create_dir_all(root)?;
    let parent = root.join(format!("{PREFIX}{}", uuid::Uuid::new_v4()));
    fs::create_dir(&parent)?;
    let result = (|| {
        let dir = files.install_checked(&parent, id, false, |p| manifest::load(p).map(drop))?;
        let next = Selected { slot, dir };
        with_lock(root, || {
            match_current(root, id, previous)?;
            replace_pointer(next.logical(), &next, previous.is_some())
        })?;
        Ok(next)
    })();
    // Failed publication never exposed the candidate. Do not delete any published generation.
    if result.is_err() {
        let _ = fs::remove_dir_all(&parent);
    }
    result
}

/// Restore only if the activation we mean to undo is still current.
pub(crate) fn restore(
    root: &Path,
    id: &str,
    current: &Selected,
    previous: &Selected,
) -> Result<()> {
    let slot = checked_slot(root, id)?;
    ensure!(slot == previous.slot, "different rollback slot");
    with_lock(root, || {
        match_current(root, id, Some(current))?;
        load(previous)?;
        replace_pointer(&slot, previous, true)
    })
}

/// Remove discovery only. Outstanding running and not-yet-started readers keep their bytes.
pub(crate) fn withdraw(root: &Path, id: &str, current: &Selected) -> Result<()> {
    let slot = checked_slot(root, id)?;
    with_lock(root, || {
        match_current(root, id, Some(current))?;
        fs::remove_file(slot)?;
        Ok(())
    })
}

