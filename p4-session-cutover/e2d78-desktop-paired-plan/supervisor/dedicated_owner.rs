//! Linux descendant supervision for an already verified, closed synthetic
//! fixture. Call only inside a new dedicated helper process before it spawns
//! anything else. Not a general workload sandbox or stock Desktop supervisor.
use std::{
    io,
    process::{Child, Command, ExitStatus},
    sync::atomic::{AtomicBool, Ordering},
};

static CLAIMED: AtomicBool = AtomicBool::new(false);

pub(super) struct DedicatedOwner {
    leader: Child,
}

pub(super) struct Drained {
    pub(super) leader: ExitStatus,
}

impl DedicatedOwner {
    /// The caller supplied the already checked exact fixture command; that
    /// authority is not constructed here. The helper must remain the sole
    /// waiter and cannot start a second command, even after this one exits.
    pub(super) fn start(command: &mut Command) -> io::Result<Self> {
        if CLAIMED.swap(true, Ordering::AcqRel) {
            return Err(io::Error::other("dedicated helper was already used"));
        }
        let mut enabled: libc::c_int = 0;
        // This affects just the dedicated helper. A different PID group or
        // session is not a separate ancestor, so adopted children still wait here.
        unsafe {
            if libc::signal(libc::SIGCHLD, libc::SIG_DFL) == libc::SIG_ERR {
                return Err(io::Error::last_os_error());
            }
            syscall(libc::prctl(
                libc::PR_SET_CHILD_SUBREAPER,
                1 as libc::c_ulong,
                0 as libc::c_ulong,
                0 as libc::c_ulong,
                0 as libc::c_ulong,
            ))?;
            syscall(libc::prctl(
                libc::PR_GET_CHILD_SUBREAPER,
                &mut enabled as *mut libc::c_int,
                0 as libc::c_ulong,
                0 as libc::c_ulong,
                0 as libc::c_ulong,
            ))?;
        }
        if enabled != 1 {
            return Err(io::Error::other("kernel did not enable helper subreaping"));
        }
        Ok(Self {
            leader: command.spawn()?,
        })
    }

    /// No signals, numeric process group assumptions, or unrelated waiters.
    /// Supervisor drives or requests authenticated graceful Core shutdown
    /// separately before polling. None never allows releasing Desktop custody.
    pub(super) fn poll_drained(&mut self) -> io::Result<Option<Drained>> {
        let Some(leader) = self.leader.try_wait()? else {
            return Ok(None);
        };
        // The successfully waited leader itself is already out of this loop.
        loop {
            let mut status: libc::c_int = 0;
            let pid = unsafe { libc::waitpid(-1, &mut status, libc::WNOHANG | libc::__WALL) };
            if pid > 0 {
                continue;
            }
            if pid == 0 {
                return Ok(None);
            }
            let error = io::Error::last_os_error();
            match error.raw_os_error() {
                Some(libc::EINTR) => continue,
                Some(libc::ECHILD) => return Ok(Some(Drained { leader })),
                _ => return Err(error),
            }
        }
    }

    #[cfg(test_witness)]
    pub(super) fn leader_returned(&mut self) -> io::Result<bool> {
        Ok(self.leader.try_wait()?.is_some())
    }

    // Only used by the synthetic native witness to release its detached child
    // with EOF. The real app uses the pinned HTTP shutdown endpoint instead.
    #[cfg(test_witness)]
    pub(super) fn take_stdin(&mut self) -> io::Result<std::process::ChildStdin> {
        self.leader
            .stdin
            .take()
            .ok_or_else(|| io::Error::other("owned input unavailable"))
    }
}

fn syscall(code: libc::c_int) -> io::Result<()> {
    if code == 0 {
        Ok(())
    } else {
        Err(io::Error::last_os_error())
    }
}
