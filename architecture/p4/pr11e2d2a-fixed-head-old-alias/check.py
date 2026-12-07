#!/usr/bin/env python3
"""Fresh fixed-head selected Core reopen after one E2d1 turn in each synthetic case."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import secrets
import selectors
import shutil
import signal
import subprocess
import tempfile
from types import FunctionType
from urllib.parse import urlencode

import hashlib
import runpy

WRITER_DRIVER = "4e38943ae9196a1406ae42a7bc2ddcd61714b578e5ead06577a0d5493d640c49"
COLD_DRIVER = "80d9a2f1acbed1e047f59096fdd20f1e74cd54d83bd5ae3631c61047cfd90bd1"
E2C1_DRIVER = "8d4c7e15649b7eff9e908b59e1c9c3c1915723e6abc3bbe4cf361953f3f2c88f"
T_HTTP = "app_server::startup::e2d2_native::cold_selected_core_reopens_confirmed_first_saved_turn"
HTTP_END = b"E2D2_COLD_HTTP_JSON="
FLOOR = 2 << 30
LIMIT = 1 << 20


def need(ok, note):
    if not ok:
        raise RuntimeError(note)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pinned_script(path, pin):
    path = path.resolve(strict=True)
    need(sha(path.read_bytes()) == pin, "controller source pin differs")
    return runpy.run_path(str(path))


def isolated_function(fn, **bindings):
    # Keep exact older helpers intact; overlay only this run's scoped capture
    # or the ignored libtest name, with no mutation to shared globals.
    return FunctionType(fn.__code__, dict(fn.__globals__, **bindings), fn.__name__,
                        fn.__defaults__, fn.__closure__)


def write_new(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)


def take_fresh_writer_case(w, h, e2, c, d, base, native, pins, backend):
    retained = []

    def record_selection(*args):
        result = w["read_cutover"](*args)
        case, roots, cutover_raw, cutover_pin, _ = result
        need(not retained and sha(cutover_raw) == cutover_pin, "duplicate or changed E2d1 selection")
        # Only now: the previous controller has already strictly validated
        # the exact selected roles/profile, source data, coordinates and E0
        # locator envelope. This runs before that controller starts the writer.
        case_path = base / "selected-original-case.json"
        raw_case = json.dumps(case, separators=(",", ":"), ensure_ascii=True).encode()
        write_new(case_path, raw_case)
        retained.append((case, roots, case_path, sha(raw_case)))
        return result

    run = isolated_function(w["run"], read_cutover=record_selection)
    done = run(c, h, e2, base, native, pins, backend)
    need(len(retained) == 1 and done["result"] == "write-confirmed" and done["writer_tests"] == 1
         and done["actual_receiver"] and done["ordinary_sibling_unchanged"], "missing genuine E2d1 write")
    case, roots, case_path, case_pin = retained[0]
    need(d["read_json"](case_path, case_pin) == case and
         done["receiver_root"] == str(roots["receiver_root"]), "old alias not retained before write")
    return done, case, roots, case_path, case_pin


def fresh_cold_projection(w, d, c, h, e2, base, done, cold_exe):
    holder, env = h["env_of"](base, "cold-projection")
    inp, turn = Path(done["cutover"]), Path(done["writer_receipt"])
    receiver, physical = Path(done["receiver_root"]), Path(done["receiver_database"])
    for path in (inp, turn, receiver, physical):
        d["require_inside"](base, path)
    cutover = d["read_json"](inp, done["cutover_sha256"])
    first = d["read_json"](turn, done["writer_receipt_sha256"])
    w["verify_writer"](e2, cutover, first)
    term = first["terminal"]
    binding = dict(scope=cutover["scope"], log_id=cutover["log_id"],
                   session_id=cutover["session_id"], incarnation=cutover["generation"])
    need(physical == receiver / binding["scope"] / binding["log_id"] / "conversation.sqlite",
         "unexpected retained closed receiver")
    base_rev, base_seal = cutover["source_cutoff"]["history_revision"], cutover["base_seal_sha256"]
    clone = holder / "receiver"
    slot = clone / binding["scope"] / binding["log_id"]
    db, before = d["snapshot"](physical, physical.parent.parent / f'.{binding["log_id"]}.write.lock',
                                holder / "capture", slot, binding, term)
    terminal = dict(receipt=dict(owner={k:term[k] for k in w["BODY_IDS"]},
                                 predecessor=term["predecessor"], current=term["current"],
                                 body_sha256=term["body_sha256"],
                                 record_sha256=d["record_digest"](binding,base_rev,base_seal,term)),
                    body=term["body"])
    pin = dict(version=1, receiver_root=str(clone), binding=binding,
               base_history_revision=base_rev, base_seal_sha256=base_seal,
               fact_count=term["fact_count"], terminal=terminal, sqlite_sha256=sha(d["data"](db)))
    cold_report = holder / "physical-cold-input.json"
    raw = json.dumps(pin, separators=(",", ":"), ensure_ascii=True).encode()
    write_new(cold_report, raw)
    env.update(PROTEUS_TEST_E2D_COLD_V1_REPORT=str(cold_report),
               PROTEUS_TEST_E2D_COLD_V1_REPORT_SHA256=sha(raw),
               PROTEUS_TEST_E2D_COLD_V2_BASE=str(inp),
               PROTEUS_TEST_E2D_COLD_V2_BASE_SHA256=done["cutover_sha256"])
    markers = h["libtest"](cold_exe,d["TEST"],holder,env,
                          ["E2D_COLD_CONFIRMED", "E2D_COLD_ADVANCED"])
    expected_terminal = {k:pin[k] for k in
                         ("binding","base_history_revision","base_seal_sha256","fact_count","sqlite_sha256")}
    expected_terminal.update(terminal_receipt=terminal["receipt"],pending_attempt=False,
                             read_only=True,closed_rollback_image=True)
    need(json.loads(markers["E2D_COLD_CONFIRMED"]) == expected_terminal and
         sha(d["data"](db)) == pin["sqlite_sha256"] and
         {f.name:sha(d["data"](f)) for f in physical.parent.iterdir()} == before,
         "native cold process changed the committed state or selected another terminal")
    adv_raw = markers["E2D_COLD_ADVANCED"].encode()
    need(0 < len(adv_raw) <= LIMIT, "oversize cold projection")
    adv = json.loads(adv_raw)
    old = cutover["seed"]
    expected_seed = dict(old,
                         conversation=dict(old["conversation"], revision=term["current"], messages=first["messages"]),
                         last_history_turn=first["last_history_turn"])
    expected = dict(schema=1, terminal=terminal["receipt"], last_history_turn=first["last_history_turn"],
                    source_cutoff=cutover["source_cutoff"],base_seal_sha256=base_seal,
                    canonical_seed_sha256=sha(e2["canon"](expected_seed)), seed=expected_seed)
    need(adv == expected and type(adv["schema"]) is int
         and len(adv["seed"]["conversation"]["messages"]) == 4
         and sha(e2["canon"](adv["seed"]["conversation"]["messages"])) == first["final_history_sha256"],
         "cold Modules projection differs from independently retained history and terminal")
    advanced_path = holder / "cold-modules-projection.json"
    write_new(advanced_path, adv_raw)
    return adv, advanced_path, sha(adv_raw), binding, db, pin["sqlite_sha256"]


def verify_http(c, port, token, case, cold):
    row, sibling = case["retired"], case["sibling"]
    alias, sid = row["session_dir"], row["session"]["session_id"]
    workspace = case["workspace_path"]
    messages = cold["seed"]["conversation"]["messages"]
    revision = cold["terminal"]["current"]["history_revision"]
    query = "?" + urlencode({"session_dir":alias})

    def ok(method, path, data=None):
        code,value = c["request"](port,method,path,token,data)
        need(code == 200, "protected fixed-head endpoint failed")
        return value

    def window():
        boot = ok("GET","/bootstrap")
        need(boot == {"cwd":workspace,"session_dir":alias}, "bootstrap changed the old alias")
        sessions = ok("GET","/sessions")
        need(len(sessions) == 1 and sessions[0]["session_dir"] == alias and
             sessions[0]["session_id"] == sid and sessions[0]["workspace_path"] == workspace
             and sessions[0]["message_count"] == len(messages) and sessions[0]["activity"]["status"] == "idle",
             "fixed-head roster differs from exact saved session")
        attach = ok("POST","/resume",{"id":"fixture-cold-reattach","session_dir":alias})
        need(attach.get("type") == "response" and attach.get("id") == "fixture-cold-reattach"
             and attach.get("ok") is True and attach.get("error") is None,
             "fixed-head reattach did not complete")
        output = attach["output"]
        need(output["session_dir"] == alias and output["workspace_path"] == workspace
             and output["activity"]["status"] == "idle", "fixed-head reattach changed the selection")
        history = ok("GET","/history"+query)
        need(len(history) == len(messages), "cold history contains missing or duplicate entries")
        for published, expected in zip(history,messages):
            need(published["message_id"] == expected["id"] and published["role"] == expected["role"].lower()
                 and published["streaming"] is False and
                 published["text"] == expected["parts"][0]["payload"]["Text"]["text"],
                 "visible cold history differs from the canonical text and identities")
        view = ok("GET","/conversation"+query)
        need(view["source"]["session_id"] == sid and view["source"]["revision"] == revision
             and view["projection"] == "conversation" and
             view["conversation"] == dict(messages=messages,revision=revision,
                                          model_context=cold["seed"]["conversation"]["model_context"]),
             "cold canonical conversation changed identity, body or fixed head")
        return boot,sessions,output,history,view

    need(c["request"](port,"GET","/bootstrap")[0] == 401, "cold listener is not private")
    before = window()
    sibling_query = "?" + urlencode({"session_dir":sibling["session_dir"]})
    need(c["request"](port,"GET","/conversation"+sibling_query,token)[0] in (400,404),
         "cold listener exposed an ordinary sibling")
    need(c["request"](port,"POST","/send",token,{"id":"cold-synthetic-no-send","session_dir":alias,
                                                     "text":"read-only cold fixture"})[0] in (403,404,405),
         "fixed-head read listener admitted a new turn")
    need(window() == before, "reads/refusals changed the published fixed head")
    return dict(protected_reads=10, exact_old_alias=True, exact_canonical_messages=len(messages),
                send_refused=True, token_required=True, sibling_hidden=True, repeat_equal=True)


def reopen_http(c, exe, cwd, env, case, cold):
    token = secrets.token_hex(32)
    env.update(PROTEUS_E2B_HTTP_TOKEN=token)
    ready = isolated_function(c["readiness_line"], T_HTTP=T_HTTP)
    pump = isolated_function(c["pump_native"], readiness_line=ready)
    cmd = [exe,"--exact",T_HTTP,"--ignored","--nocapture","--test-threads=1"]
    with subprocess.Popen(cmd,cwd=cwd,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE,start_new_session=True,bufsize=0) as proc, selectors.DefaultSelector() as poll:
        try:
            poll.register(proc.stdout,selectors.EVENT_READ,"out")
            poll.register(proc.stderr,selectors.EVENT_READ,"err")
            out,err = bytearray(),bytearray()
            port = pump(poll,35,out,err,True)
            result = verify_http(c,port,token,case,cold)
            proc.stdin.write(b"stop\n")
            proc.stdin.close()
            pump(poll,12,out,err,False)
            proc.wait(timeout=3)
            lines = bytes(out).splitlines()
            need(proc.returncode == 0 and sum(ready(line) is not None for line in lines) == 1
                 and bytes(out).count(b"running 1 test") == 1
                 and b"test result: ok. 1 passed; 0 failed; 0 ignored;" in out,
                 "fresh cold Core did not stop cleanly")
            reports = [line.partition(HTTP_END)[2] for line in lines if HTTP_END in line]
            current = cold["terminal"]["current"]
            expected = dict(retired_uuid=case["retired"]["session"]["session_id"],
                            sibling_uuid=case["sibling"]["session"]["session_id"],
                            session_seq=current["session_seq"],history_revision=current["history_revision"],
                            messages=len(cold["seed"]["conversation"]["messages"]),imports=1,model_calls=0,
                            workflow_calls=0,writer_launches=0,runtime_pid=proc.pid)
            need(len(reports) == 1 and json.loads(reports[0]) == expected,
                 "fresh cold Core did not independently report exact inert setup")
            return dict(**result, exact_head=current, imports=1, model_calls=0, workflow_calls=0,
                        writer_launches=0, fresh_core_process=True)
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid,signal.SIGKILL)


def run_case(w, d, c, h, e2, parent, native, pins, backend):
    base = h["mkdir"](parent / backend)
    done, case, roots, case_file, case_sha = take_fresh_writer_case(w,h,e2,c,d,base,native,pins,backend)
    live_guard = lambda: {key:c["stat_tree"](h,val) for key,val in roots.items()}
    before = live_guard()
    cold, cold_file, cold_sha, binding, clone, clone_sha = fresh_cold_projection(
        w,d,c,h,e2,base,done,native["cold_modules"])
    need(live_guard() == before, "cold Modules phase mutated original guarded roots")
    # Bind the immutable proof to the *pre-writer* retained selection, not a
    # path or UUID returned by the cold worker. Old AppConfig is not the AR
    # one-turn runtime config; this launches the inert read lane only.
    core_state = dict(cold, case_sha256=case_sha, binding=binding)
    core_state_path = base / "cold-core-input.json"
    core_raw = json.dumps(core_state, separators=(",", ":"), ensure_ascii=True).encode()
    write_new(core_state_path,core_raw)
    cwd, env = h["env_of"](base,"fresh-core-read")
    case_raw = d["data"](case_file,LIMIT)
    need(sha(case_raw) == case_sha, "pre-writer case packet changed before fresh Core")
    env.update(PROTEUS_E2B_CASE_JSON=case_raw.decode(),
               PROTEUS_E2C1_PROFILE_SHAPE="flat",
               PROTEUS_E2B_WORKER_ELF=str(native["stock"]),
               PROTEUS_E2B_WORKER_CWD=str(roots["worker_cwd"]),
               PROTEUS_E2D2_COLD_STATE=str(core_state_path),
               PROTEUS_E2D2_COLD_STATE_SHA256=sha(core_raw))
    result = reopen_http(c,native["reopen_core"],cwd,env,case,cold)
    need(live_guard() == before and sha(d["data"](clone)) == clone_sha
         and sha(d["data"](core_state_path)) == sha(core_raw)
         and sha(d["data"](cold_file)) == cold_sha and sha(d["data"](case_file)) == case_sha
         and sha(d["data"](Path(done["writer_receipt"]))) == done["writer_receipt_sha256"]
         and sha(d["data"](Path(done["cutover"]))) == done["cutover_sha256"],
         "fresh Core changed original receiver, source, profile or receipts")
    return dict(**result, backend=backend, unchanged_source_receiver_sibling=True,
                one_actual_coordinator_ack=True, one_accepted_turn=True,
                old_alias_case_sha256=case_sha, cold_projection_sha256=cold_sha,
                history_sha256=done["canonical_history_sha256"],
                writer_receipt_sha256=done["writer_receipt_sha256"])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("writer-controller","cold-controller","e2c1-controller","e0b-controller","e2a-controller",
                 "core-elf","producer-elf","reader-elf","stock-elf","conversation-elf","reference-elf",
                 "ordinary-elf","cold-modules-elf","reopen-core-elf","native-lock","output-parent"):
        p.add_argument("--"+name,type=Path,required=True)
    for name in ("core","producer","cold-modules","reopen-core"):
        p.add_argument("--"+name+"-sha256",required=True)
    args = p.parse_args()
    os.umask(0o077)
    w = pinned_script(args.writer_controller, WRITER_DRIVER)
    d = pinned_script(args.cold_controller, COLD_DRIVER)
    c = pinned_script(args.e2c1_controller, E2C1_DRIVER)
    h = c["load_helper"](args.e0b_controller,c["E0B"])
    e2 = c["load_helper"](args.e2a_controller,c["E2A"])
    pins = dict(core=args.core_sha256,producer=args.producer_sha256,
                reader=w["E2C1_READER"],stock=w["E2C1_STOCK"],conversation=w["AR_WRITER"],
                reference=w["AR_REFERENCE"],ordinary=w["AR_ORDINARY"],
                cold_modules=args.cold_modules_sha256,reopen_core=args.reopen_core_sha256)
    native = {k:h["elf"](getattr(args,k+"_elf"),v) for k,v in pins.items()}
    need(len(set(native.values())) == len(native), "native roles must be distinct pinned artifacts")
    root = args.output_parent.resolve(strict=True)
    need(root.is_dir() and root.stat().st_uid == os.getuid() and root.stat().st_mode & 0o077 == 0,
         "work root must be owned and private")
    lock = args.native_lock.resolve(strict=True)
    with lock.open("rb") as fd:
        fcntl.flock(fd.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        run = Path(tempfile.mkdtemp(prefix="e2d2-reopen-",dir=root))
        cases = {}
        for backend in ("jsonl","sqlite"):
            need(all(shutil.disk_usage(p).free >= FLOOR for p in (run,lock.parent)), "stand below disk floor")
            try:
                cases[backend] = run_case(w,d,c,h,e2,run,native,pins,backend)
            except RuntimeError as exc:
                raise RuntimeError(f"{backend}: {exc}") from exc
        for k,path in native.items():
            h["elf"](path,pins[k])
        summary = dict(result="passed",scope="private-old-alias-fixed-head-cold-core",
                       cases=cases,native_sha256=pins,ordinary_cli_desktop=False,
                       original_profiles_used_only_for_read_admission=True,cold_modules_copy_only=True)
        raw = (json.dumps(summary,sort_keys=True)+"\n").encode()
        write_new(run/"verified-reopen.json",raw)
        print(raw.decode(),end="")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError,ValueError,OSError,KeyError,TypeError,IndexError,subprocess.SubprocessError) as exc:
        raise SystemExit("E2d2 controller failed: " + (str(exc) if type(exc) is RuntimeError else type(exc).__name__))
