"""Physical H1 and cold recovery oracles for the 05f private aggregate CLI only.

Drive exactly the published process_gate.Driver; this module runs no fixture shim
of its own. The fixture's binding is derived here, not copied from a stored row.
"""
import hashlib
import json
import uuid
from pathlib import Path

FORMATS = ("sqlite-execution-log", "jsonl-execution-log")


def require(test, message):
    if not test:
        raise ValueError(message)


def canonical(value):
    return json.dumps(value, ensure_ascii=True, separators=(",", ":"), sort_keys=True).encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def expect_row(implementation="fold"):
    require(implementation in ("fold", "sorted"), "unsupported private implementation")
    def stable(purpose):
        encoded = canonical(["proteus.local-aggregate."+purpose+"/v1", ["dual-fixture", "same", "aggregate/v1"]])
        b = bytearray(hashlib.sha256(encoded).digest()[:16])
        b[6] = (b[6] & 0x0f) | 0x80
        b[8] = (b[8] & 0x3f) | 0x80
        return str(uuid.UUID(bytes=bytes(b)))
    return dict(schema="ExecutionLog/v1", sequence=1, generation=stable("incarnation"),
                log_id=stable("log"), execution_id=stable("execution"),
                operation_id=stable("admit"), record_id=stable("admission-record"),
                fact=dict(type="admitted", implementation=implementation, count=4,
                          input_sha256=sha(canonical({"values":[5,-4,10,0]})),
                          completion=dict(operation_id=stable("accept"), record_id=stable("result-record"))))


def capture(pg, root, fmt, expected_row=None, implementation="fold"):
    """Can be taken while the parent is paused at the ACK/dispatch barrier."""
    require(fmt in FORMATS, "needs an execution log (not the legacy aggregate format)")
    exact = expect_row(implementation)
    if expected_row is not None:
        require(canonical(exact)==canonical(expected_row), "wire H1 differs from independent admission expectation")
    rows = pg.physical(Path(root), fmt)
    require(len(rows)==1, "expected only H1, found %s physical rows"%len(rows))
    sequence, key, row = rows[0]
    require(type(sequence) is int and sequence==1 and key==exact["operation_id"] and canonical(row)==canonical(exact),
            "physical H1 bytes/outer key do not match exact independent identity, input, and implementation")
    return dict(format=fmt, implementation=implementation, row_sha256=sha(canonical(exact)),
                execution_id=exact["execution_id"])


def check_h1(pg, root, anchor):
    actual = capture(pg, root, anchor["format"], implementation=anchor["implementation"])
    require(actual==anchor, "H1 changed across boundary")
    return actual


def read_event_check(events, fmt):
    expected = [dict(t="call",m="initialize",mode="open_existing",fmt=fmt+"/v1"),
                dict(t="reply",m="initialize",state="ok"),
                dict(t="call",m="accepted",mode="open_existing",fmt=fmt+"/v1"),
                dict(t="reply",m="accepted",state="unconfirmed")]
    require(events==expected, "cold RPC trace not exactly initialize/accepted, both read-only: "+repr(events))


def verify_cold(pg, driver, anchor):
    """Call only AFTER all writers have terminated. Driver.cli enforces observed exit, empty output and diagnostic."""
    fmt = anchor["format"]
    def durable():
        return pg.durable_snapshot(pg.snapshot(driver.root), fmt)
    check_h1(pg, driver.root, anchor)
    base = durable()
    result = []
    for verb in ("show", "run"):
        output, events, opens = driver.cli(fmt, verb=verb, imp=anchor["implementation"], fail=True)
        require(output==b"", "unconfirmed open emitted a receipt")
        require(opens==["host"], "cold open dispatched a provider or emitted a commit marker: "+repr(opens))
        read_event_check(events,fmt)
        check_h1(pg, driver.root, anchor)
        require(durable()==base, "cold open changed durable bytes or paths: "+verb)
        result.append(dict(verb=verb, state="unconfirmed", storage_calls=["initialize","accepted"],
                           provider_execs=0, row_sha256=anchor["row_sha256"]))
    return dict(anchor=anchor, cold_reads=result, durable_sha256=sha(canonical(base)))


def provider_marker(marker, anchor):
    """Check an already parsed child-method entry marker, including input digest and typed value kinds."""
    require(isinstance(marker, dict) and set(marker)=={"pid","method","implementation","count","values"},
            "unexpected provider marker schema")
    require(type(marker["pid"]) is int and marker["pid"]>1, "invalid provider pid")
    require(marker["implementation"]==anchor["implementation"] and marker["method"]=="calculation.aggregate",
            "worker started but did not enter expected aggregate method")
    expected=expect_row(anchor["implementation"])
    require(anchor["row_sha256"]==sha(canonical(expected)) and anchor["execution_id"]==expected["execution_id"],
            "provider anchor mismatch")
    vs=marker["values"]
    require(type(vs) is list and all(type(x) is int for x in vs) and type(marker["count"]) is int
            and marker["count"]==len(vs)==expected["fact"]["count"]
            and sha(canonical({"values":vs}))==expected["fact"]["input_sha256"],
            "provider processed different typed input than durable admission")
    return marker["pid"]


def live_provider(marker_path, anchor, host_path, host_pid):
    """Call while marker child is blocked and parent is alive, BEFORE requesting cancellation."""
    import os
    pid=provider_marker(json.loads(Path(marker_path).read_bytes()),anchor)
    require(type(host_pid) is int and host_pid>1 and pid!=host_pid, "not a separate worker")
    child=Path("/proc")/str(pid)
    require((child/"exe").samefile(host_path), "provider was not the instrumented self-exec inode")
    args=(child/"cmdline").read_bytes().split(b"\0")
    require(args[-2:]==[("--internal-aggregate-"+anchor["implementation"]).encode(),b""], "not the selected self-exec mode")
    stat=(child/"stat").read_text().rsplit(")",1)[1].split()
    ticks=int(stat[19])
    # Allow a process launcher between CLI and child, but not another CLI with same binary.
    seen={pid}; ancestor=int(stat[1])
    while ancestor!=host_pid:
        require(ancestor>1 and ancestor not in seen,"worker is not a descendant of this fixture host")
        seen.add(ancestor)
        ancestor=int((Path("/proc")/str(ancestor)/"stat").read_text().rsplit(")",1)[1].split()[1])
    return dict(pid=pid, start_ticks=ticks, method="calculation.aggregate",
                input_sha256=expect_row(anchor["implementation"])["fact"]["input_sha256"])


def verify_attempt_count(opens):
    """Private inotify directory includes distinct ordered admission marker and provider executable opens."""
    selected=[x for x in opens if x in ("host","admitted","terminal","precommit")]
    require(selected==["host","admitted","host"], "unexpected provider exec count/order or H2: "+repr(opens))
    return 1
