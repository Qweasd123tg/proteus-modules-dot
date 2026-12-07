//! Private executable ONLY for the E79 Linux acceptance. No installer, GUI, real
//! user profile, arbitrary payload executable or external socket endpoint.
#[path = "../pr11e2e79-supervisor/dedicated_owner.rs"]
mod dedicated_owner;
#[path = "../pr11e2e79-supervisor/wire.rs"]
mod wire;

use std::{
    env, fs,
    io::{self, Read as _, Write as _},
    os::{fd::FromRawFd as _, unix::net::UnixStream},
    path::Path,
    process::Command,
    thread,
    time::{Duration, Instant},
};

const GOOD: &[u8] = b"{\"type\":\"http_ready\",\"origin\":\"http://127.0.0.1:4660\"}\n";
const BAD: &[u8] = b"{\"type\":\"http_ready\",\"origin\":\"http://127.0.0.2:4660\"}\n";
const TEST_TOKEN: &[u8; 36] = b"357ca43f-f022-4ceb-8e3b-650007aa2d8f";

fn wait(path: &str) -> io::Result<()> {
    let deadline = Instant::now() + Duration::from_secs(15);
    while !Path::new(path).try_exists()? {
        if Instant::now() > deadline {
            return Err(io::Error::new(io::ErrorKind::TimedOut, path.to_owned()));
        }
        thread::sleep(Duration::from_millis(10));
    }
    Ok(())
}

fn publish(name: &str, number: u32) -> io::Result<()> {
    let part = format!("{name}.part");
    fs::write(&part, number.to_string())?;
    fs::rename(part, name)
}

fn recipe(case: &str) -> io::Result<()> {
    // This is the fresh, *single-threaded* fixture leader. A dedicated helper
    // owns its subtree; this test never signals a detached process by numeric PID.
    publish("leader", std::process::id())?;
    let pid = unsafe { libc::fork() };
    if pid < 0 {
        return Err(io::Error::last_os_error());
    }
    if pid == 0 {
        // Do not keep the leader's readiness pipe artificially open.
        unsafe { libc::close(1); }
        if unsafe { libc::setsid() } < 0 {
            unsafe { libc::_exit(71); }
        }
        let ok = publish("descendant", std::process::id())
            .and_then(|_| wait("release.descendant")).is_ok();
        unsafe { libc::_exit(if ok { 0 } else { 72 }); }
    }
    wait("descendant")?;
    if case != "silent" {
        let mut out = io::stdout().lock();
        out.write_all(if case == "reject" { BAD } else { GOOD })?;
        out.flush()?;
    }
    wait("release.leader")
}

fn helper(case: &str) -> io::Result<()> {
    // The test driver gives us a socketpair peer as stdin. Consume only the
    // fixed test token; never accept an executable path, env override or argv
    // for production. The pinned production installer has a separate gate.
    let mut socket = unsafe { UnixStream::from_raw_fd(0) };
    let mut token = [0; 36];
    socket.read_exact(&mut token)?;
    if &token != TEST_TOKEN {
        return Err(io::Error::other("wrong witness token"));
    }
    let mut cmd = if case == "spawn-error" {
        // Fixed non-executable kernel device; no user-selected command.
        Command::new("/dev/null")
    } else {
        Command::new(env::current_exe()?)
    };
    cmd.env_clear().args(["--fixture", case]);
    wire::run_owner(socket, &mut cmd, |line| {
        if line == GOOD {
            Ok(4660)
        } else {
            Err(io::Error::other("not the synthetic readiness frame"))
        }
    })?;
    // Deterministically separate receipt arrival from helper exit; production
    // code is not changed. The outer lock must still be held here.
    wait("release.helper")?;
    if case == "bad-exit" {
        return Err(io::Error::other("injected post-receipt helper exit failure"));
    }
    Ok(())
}

fn main() -> io::Result<()> {
    let argv = env::args().skip(1).collect::<Vec<_>>();
    match argv.as_slice() {
        [role, case] if ["ready", "reject", "silent", "bad-exit", "bad-command", "spawn-error"].contains(&case.as_str()) => {
            if role == "--fixture" {
                recipe(case)
            } else if role == "--e79-witness" {
                helper(case)
            } else {
                Err(io::Error::other("unexpected role"))
            }
        }
        _ => Err(io::Error::other("expected a closed witness role and case")),
    }
}
