// Local data-store acceptance fixture. No Core, model, or worker execution.
use std::{env, path::Path};

use anyhow::{Result, bail, ensure};
use proteus_contracts::{
    contracts::execution_result::{ExecutionResultLookup, ExecutionResultReader, InlineResult},
    domain::ExecutionId,
};
use session_storage::execution_results::{Admission, ResultReader, ResultWriter};
use uuid::Uuid;

fn id(n: u128) -> ExecutionId {
    ExecutionId::from_uuid(Uuid::from_u128(n))
}

fn main() -> Result<()> {
    let args: Vec<_> = env::args_os().collect();
    let [_, mode, owner] = args.as_slice() else {
        bail!("expected fixture mode and trusted temporary directory");
    };
    let owner = Path::new(owner);
    match mode.to_str() {
        Some("admit-fixture") => first(owner),
        Some("retry-fixture") => retry(owner),
        Some("read-fixture") => read(owner),
        _ => bail!("invalid fixture mode"),
    }
}

fn submission(n: u128) -> session_storage::execution_results::SubmissionId {
    session_storage::execution_results::SubmissionId::from_uuid(Uuid::from_u128(n))
}

fn proposed(n: u128, tag: u8) -> Admission {
    Admission {
        id: id(n),
        operation_digest: [tag; 32],
    }
}

fn first(owner: &Path) -> Result<()> {
    use session_storage::execution_results::AdmitOutcome;
    let result = ResultWriter::open(owner)?.admit(submission(101), proposed(1, 7))?;
    let AdmitOutcome::New(original) = result else {
        bail!("first submission was not new");
    };
    ensure!(original == id(1));
    println!(
        "{{\"pid\":{},\"created\":true,\"original_id\":\"{}\"}}",
        std::process::id(),
        original
    );
    Ok(())
}

fn retry(owner: &Path) -> Result<()> {
    use session_storage::execution_results::AdmitOutcome;
    let writer = ResultWriter::open(owner)?;
    let AdmitOutcome::Existing(retained) = writer.admit(submission(101), proposed(2, 7))? else {
        bail!("retry produced a new admission");
    };
    let AdmitOutcome::New(next) = writer.admit(submission(102), proposed(3, 7))? else {
        bail!("an intended equal operation with a different key was lost");
    };
    ensure!(retained == id(1) && next == id(3));
    ensure!(writer.admit(submission(101), proposed(4, 8)).is_err());
    writer.record(proposed(3, 7), &InlineResult::new("sum/u8/v1", &[11])?)?;
    println!(
        "{{\"pid\":{},\"retry_created\":false,\"retained_id\":\"{}\",\"next_created\":true,\"next_id\":\"{}\",\"different_input_rejected\":true}}",
        std::process::id(),
        retained,
        next
    );
    Ok(())
}

fn read(owner: &Path) -> Result<()> {
    let reader = ResultReader::open(owner)?;
    ensure!(reader.lookup(id(1))? == ExecutionResultLookup::Admitted);
    ensure!(reader.lookup(id(2))? == ExecutionResultLookup::NotFound);
    ensure!(reader.lookup(id(4))? == ExecutionResultLookup::NotFound);
    let ExecutionResultLookup::Completed(result) = reader.lookup(id(3))? else {
        bail!("missing separate operation result");
    };
    ensure!(result.type_tag() == "sum/u8/v1" && result.bytes() == [11]);
    println!(
        "{{\"pid\":{},\"initial_admitted\":true,\"candidate_missing\":true,\"second_result\":11}}",
        std::process::id()
    );
    Ok(())
}
