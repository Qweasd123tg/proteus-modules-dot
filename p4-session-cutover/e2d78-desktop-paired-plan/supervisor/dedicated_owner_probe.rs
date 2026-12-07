mod dedicated_owner;
use dedicated_owner::DedicatedOwner;
use std::{
    io,
    process::{Command, Stdio},
    thread::sleep,
    time::{Duration, Instant},
};

fn main() -> io::Result<()> {
    let mut command = Command::new("python3");
    command
        .args([
            "-IB",
            "-c",
            "import os; pid = os.fork(); os._exit(0) if pid else None; os.setsid(); os.read(0, 1); os._exit(0)",
        ])
        .stdin(Stdio::piped());
    let mut owner = DedicatedOwner::start(&mut command)?;
    let held = owner.take_stdin()?;
    let deadline = Instant::now() + Duration::from_secs(3);
    while !owner.leader_returned()? {
        assert!(Instant::now() < deadline, "fixture leader did not exit");
        sleep(Duration::from_millis(10));
    }
    assert!(
        owner.poll_drained()?.is_none(),
        "cannot release while the separately grouped descendant is alive"
    );
    assert!(DedicatedOwner::start(&mut command).is_err());
    drop(held);
    let deadline = Instant::now() + Duration::from_secs(3);
    loop {
        if let Some(result) = owner.poll_drained()? {
            assert!(result.leader.success());
            println!(
                "PASS: native Rust supervisor waited its Core stand-in and a detached descendant"
            );
            break;
        }
        assert!(
            Instant::now() < deadline,
            "adopted descendant did not drain"
        );
        sleep(Duration::from_millis(10));
    }
    Ok(())
}
