// Local acceptance fixture: two processes, one ordinary data store, no Core.
use std::{env, path::Path};

use anyhow::{Result, bail, ensure};
use proteus_contracts::contracts::execution_result::{
    ExecutionResultLookup, ExecutionResultReader, InlineResult,
};
use proteus_contracts::domain::ExecutionId;
use session_storage::execution_results::{ResultReader, ResultWriter};
use uuid::Uuid;

fn id(number: u128) -> ExecutionId {
    ExecutionId::from_uuid(Uuid::from_u128(number))
}

fn main() -> Result<()> {
    let args: Vec<_> = env::args_os().collect();
    let [_, mode, owner] = args.as_slice() else {
        bail!("expected fixture mode and trusted temporary directory");
    };
    let owner = Path::new(owner);
    match mode.to_str() {
        Some("write-fixture") => {
            store_fixture(owner)?;
            println!(
                "{{\"pid\":{},\"admitted\":3,\"written\":2}}",
                std::process::id()
            );
        }
        Some("read-fixture") => {
            read_fixture(owner)?;
            println!(
                "{{\"pid\":{},\"values\":[5,11,5],\"admitted_without_result\":true,\"unknown\":true}}",
                std::process::id()
            );
        }
        _ => bail!("invalid fixture mode"),
    }
    Ok(())
}

fn admission(number: u8) -> session_storage::execution_results::Admission {
    session_storage::execution_results::Admission {
        id: id(u128::from(number)),
        operation_digest: [number; 32],
    }
}

fn store_fixture(owner: &Path) -> Result<()> {
    use session_storage::execution_results::AdmitOutcome;

    let writer = ResultWriter::open(owner)?;
    for number in [1, 2, 3] {
        ensure!(writer.admit(admission(number))? == AdmitOutcome::New);
    }
    for (number, sum) in [(1, 5), (2, 11)] {
        writer.record(admission(number), &InlineResult::new("sum/u8/v1", &[sum])?)?;
    }
    Ok(())
}

fn read_fixture(owner: &Path) -> Result<()> {
    check_results(&ResultReader::open(owner)?)
}

fn check_results(reader: &dyn ExecutionResultReader) -> Result<()> {
    for (number, expected) in [(1, 5), (2, 11), (1, 5)] {
        let ExecutionResultLookup::Completed(value) = reader.lookup(id(number))? else {
            bail!("missing completed fixture {number}");
        };
        ensure!(value.type_tag() == "sum/u8/v1" && value.bytes() == [expected]);
    }
    ensure!(reader.lookup(id(3))? == ExecutionResultLookup::Admitted);
    ensure!(reader.lookup(id(4))? == ExecutionResultLookup::NotFound);
    Ok(())
}
