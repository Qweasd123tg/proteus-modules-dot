//! Linux-only black-box fixture. Run only against two trusted local standalone workers.
use anyhow::{Context, Result, ensure};
use proteus_contracts::{
    contracts::{
        ExecutionAttribution, PROCESS_TOOL_INVOKE_METHOD, ProcessComponentExportRef,
        ProcessToolInvokeInput, ProcessToolInvokeResponse,
    },
    domain::{ToolCall, new_call_id, new_execution_id},
};
use proteus_module_protocol::{
    ProcessComponentBinding, ProcessExportBinding, current_process_contract_authority,
    v3::{ComponentBroker, ComponentBrokerOptions, InvocationTerminal},
};
use proteus_process_host::ProcessSpec;
use serde_json::{Value, json};
use std::{
    env, fs,
    io::ErrorKind,
    path::{Path, PathBuf},
    time::{Duration, Instant},
};

fn executable(var: &str) -> Result<String> {
    let path = fs::canonicalize(env::var_os(var).context(var.to_owned())?)?;
    ensure!(path.is_file(), "{var} is not a file");
    path.into_os_string()
        .into_string()
        .map_err(|_| anyhow::anyhow!("non-UTF-8 executable path"))
}
fn bind(binary: &str, db: &Path) -> Result<(ComponentBroker, ProcessComponentExportRef)> {
    bind_worker(ProcessSpec::new(binary), db)
}

fn bind_worker(
    spec: ProcessSpec,
    db: &Path,
) -> Result<(ComponentBroker, ProcessComponentExportRef)> {
    let authority = current_process_contract_authority("tool").context("tool authority")?;
    let export = ProcessExportBinding::new(
        "tool",
        "sqlite_memory",
        authority.contract_version,
        json!({"path": db}),
    )?;
    let target = export.export_ref();
    let binding = ProcessComponentBinding::new("p5-sqlite-memory", [export])?;
    let broker = ComponentBroker::connect(
        spec.cwd(db.parent().unwrap()),
        binding,
        ComponentBrokerOptions::default(),
    )?;
    Ok((broker, target))
}
fn call(
    broker: &ComponentBroker,
    target: &ProcessComponentExportRef,
    cwd: &Path,
    name: &str,
    args: Value,
) -> Result<Value> {
    let input = ProcessToolInvokeInput {
        call: ToolCall::new(new_call_id(), name, args),
        cwd: cwd.into(),
        attribution: ExecutionAttribution::detached(new_execution_id()),
        skills: Default::default(),
    };
    let rt = tokio::runtime::Builder::new_current_thread().build()?;
    let out = rt.block_on(broker.invoke(
        target,
        PROCESS_TOOL_INVOKE_METHOD,
        serde_json::to_value(input)?,
        Duration::from_secs(10),
    ))?;
    let InvocationTerminal::Success(value) = out else {
        anyhow::bail!("{name}: {out:?}")
    };
    let response: ProcessToolInvokeResponse = serde_json::from_value(value)?;
    ensure!(response.result.ok, "{name}: {:?}", response.result);
    Ok(response.result.metadata)
}
fn stop(broker: ComponentBroker) -> Result<u32> {
    let pid = broker.snapshot()?.pid.context("no live worker PID")?;
    let proc = PathBuf::from(format!("/proc/{pid}"));
    ensure!(proc.is_dir(), "PID not live before drop");
    drop(broker);
    let start = Instant::now();
    loop {
        match fs::metadata(&proc) {
            Err(e) if e.kind() == ErrorKind::NotFound => return Ok(pid),
            Err(e) => return Err(e.into()),
            Ok(_) if start.elapsed() < Duration::from_secs(5) => {
                std::thread::sleep(Duration::from_millis(10))
            }
            _ => anyhow::bail!("worker PID {pid} still present"),
        }
    }
}
// Verify the entire directory so a surviving rollback journal, WAL or SHM is not overlooked.
fn snapshot(dir: &Path) -> Result<std::collections::BTreeMap<std::ffi::OsString, Vec<u8>>> {
    fs::read_dir(dir)?
        .map(|entry| {
            let entry = entry?;
            Ok((entry.file_name(), fs::read(entry.path())?))
        })
        .collect()
}
#[test]
fn old_writer_new_reader_and_future_refusal() -> Result<()> {
    let old = executable("P5_OLD_SQLITE_WORKER")?;
    let candidate = executable("P5_NEW_SQLITE_WORKER")?;
    let tmp = tempfile::tempdir()?;
    let root = fs::canonicalize(tmp.path())?;
    let db = root.join("v0.db");
    let fact = json!({"kind":"fact", "content":"atlasneedle synthetic cold record", "metadata":{"evidence":[0,"π",true], "scope":"fixture"}});
    let (writer, target) = bind(&old, &db)?;
    call(&writer, &target, &root, "remember_fact", fact.clone())?;
    let writer_pid = stop(writer)?;
    let legacy = snapshot(&root)?;
    ensure!(
        legacy.len() == 1,
        "expected one closed SQLite file with no sidecars"
    );
    let mut future = fs::read(&db)?;
    ensure!(
        future.len() >= 100
            && future.starts_with(b"SQLite format 3\0")
            && future[60..64] == [0; 4]
            && future[68..72] == [0; 4],
        "not an unmarked legacy SQLite fixture"
    );
    let (reader, target) = bind(&candidate, &db)?;
    let data = call(
        &reader,
        &target,
        &root,
        "recall_memory",
        json!({"query":"atlasneedle","limit":2}),
    )?;
    ensure!(
        data["items"] == json!([fact]),
        "cold read did not return the original single fact and metadata"
    );
    let recent = call(
        &reader,
        &target,
        &root,
        "recall_memory",
        json!({"query":"","limit":2}),
    )?;
    ensure!(
        recent["items"] == json!([fact]),
        "cold recent read differs from original fact"
    );
    let reader_pid = stop(reader)?;
    ensure!(
        snapshot(&root)? == legacy,
        "candidate changed the legacy fixture during read"
    );
    // SQLite user_version: big-endian word at offset 60. Only touch a new copy.
    let neg = root.join("future");
    fs::create_dir(&neg)?;
    let future_db = neg.join("future.db");
    future[60..64].copy_from_slice(&777_i32.to_be_bytes());
    fs::write(&future_db, future)?;
    let before = snapshot(&neg)?;
    // Broker stderr is intentionally drained; capture it outside the DB snapshot.
    let stderr = root.join("future-worker.stderr");
    let capture = ProcessSpec::new("/bin/sh")
        .arg("-c")
        .arg(r#"exec "$1" 2> "$2""#)
        .arg("p5-memory-fixture")
        .arg(&candidate)
        .arg(stderr.to_str().context("non-UTF-8 scratch path")?);
    let reason = match bind_worker(capture, &future_db) {
        Ok((broker, _)) => {
            drop(broker);
            anyhow::bail!("future database unexpectedly admitted")
        }
        Err(err) => format!("{err:#}"),
    };
    let diagnostic = fs::read_to_string(&stderr)?;
    ensure!(
        reason.contains("initialization")
            && diagnostic.contains("unsupported sqlite-memory database")
            && diagnostic.contains("user_version=777"),
        "wrong rejection: {reason}; worker stderr: {diagnostic}"
    );
    ensure!(snapshot(&neg)? == before, "future fixture was modified");
    println!(
        "old PID {writer_pid} exited; candidate PID {reader_pid} retrieved same fact and metadata after cold start, then exited; future_version=777 denied at export bind; both database snapshots unchanged; error={reason}"
    );
    Ok(())
}
