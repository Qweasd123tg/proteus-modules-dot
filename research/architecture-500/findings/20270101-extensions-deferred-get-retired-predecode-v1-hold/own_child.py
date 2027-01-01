#!/usr/bin/env python3
"""Own a new process group from Popen construction through unreaped cleanup."""
import signal,subprocess
from contextlib import contextmanager
from phase_supervision import cleanup_group,leader_exited

_pending=None
_critical=False

def interrupt(signum,_frame):
    global _pending
    _pending=signum
    if not _critical:
        raise InterruptedError(f"phase interrupted by signal {signum}")

def install():
    for sig in (signal.SIGINT,signal.SIGTERM):
        signal.signal(sig,interrupt)

def pending():
    if _pending is not None:
        raise InterruptedError(f"phase interrupted by signal {_pending}")

@contextmanager
def owned(argv,*,cleanup=None,**kwargs):
    """Defer Python signal exceptions while creating/reaping own child.

    The helper retains the Popen handle across the yield and until cleanup.
    No poll()/wait() before cleanup: waitid WNOWAIT preserves the unreaped
    leader and therefore prevents reuse of its group ID. The caller must
    wait using leader_exited, not reap the leader itself.
    """
    global _critical
    pending()
    child=None
    if cleanup is None:cleanup={}
    else:assert not cleanup
    finished=False
    try:
        _critical=True
        assert kwargs.pop("start_new_session",True) is True
        child=subprocess.Popen(argv,start_new_session=True,**kwargs)
        # Keep deferral active for the entire ownership interval. The
        # polling loop explicitly calls pending(), so repeated signals
        # cannot interrupt the finally block before group cleanup.
        pending()
        yield child,cleanup
        finished=True
    finally:
        _critical=True
        try:
            if child is not None:
                cleanup.update(cleanup_group(child))
        finally:
            _critical=False
        # Repeated signals during cleanup are delivered only after reaping.
        pending()
        if child is not None:
            assert not cleanup["live_after"] and not cleanup["inspection_errors"] and not cleanup["kill_errors"],cleanup
            if finished:
                # Successful leader exit must not leave descendants running.
                assert not cleanup["live_before"],cleanup
