"""Linux-only witness: no signals, no cgroup writes, no real profile or Core."""
import ctypes
import os
import time

PR_SET_CHILD_SUBREAPER = 36
PR_GET_CHILD_SUBREAPER = 37
libc = ctypes.CDLL(None, use_errno=True)
libc.prctl.restype = ctypes.c_int


def prctl(option, arg):
    result = libc.prctl(option, arg, 0, 0, 0)
    if result != 0:
        code = ctypes.get_errno()
        raise OSError(code, os.strerror(code))


def wait_known(pid, deadline):
    while time.monotonic() < deadline:
        waited, status = os.waitpid(pid, os.WNOHANG)
        if waited:
            assert os.waitstatus_to_exitcode(status) == 0, (waited, status)
            return waited
        time.sleep(.01)
    raise TimeoutError("owned synthetic child still running")


def main():
    # Entire script is one dedicated supervisor with no unrelated children.
    prctl(PR_SET_CHILD_SUBREAPER, 1)
    out = ctypes.c_int()
    prctl(PR_GET_CHILD_SUBREAPER, ctypes.byref(out))
    assert out.value == 1
    hold_read, hold_write = os.pipe()
    ready_read, ready_write = os.pipe()
    leader = os.fork()
    if leader == 0:
        os.close(hold_write)
        os.close(ready_read)
        nested = os.fork()
        if nested == 0:
            # Neither a different PGID nor a different session lets this owned
            # descendant outlive the dedicated parent unnoticed.
            os.setsid()
            os.write(ready_write, str(os.getpid()).encode())
            os.close(ready_write)
            assert os.read(hold_read, 1) == b""
            os._exit(0)
        os.close(ready_write)
        os.close(hold_read)
        os._exit(0)
    os.close(hold_read)
    os.close(ready_write)
    try:
        detached = int(os.read(ready_read, 64))
        assert detached != leader and os.getsid(detached) == detached
        assert wait_known(leader, time.monotonic() + 3) == leader
        assert os.waitpid(-1, os.WNOHANG) == (0, 0), "leader exit is not tree exit"
    finally:
        os.close(ready_read)
        os.close(hold_write)
    assert wait_known(-1, time.monotonic() + 3) == detached
    try:
        os.waitpid(-1, os.WNOHANG)
    except ChildProcessError:
        print("PASS: waited leader, saw adopted detached live child, reaped it, then ECHILD")
    else:
        raise AssertionError("dedicated supervisor still has a child")


if __name__ == "__main__":
    main()
