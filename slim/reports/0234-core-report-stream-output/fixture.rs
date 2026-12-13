pub(crate) use proteus_contracts::{contracts, domain};
mod aggregate_execution;
mod digest_hex;
mod json_size;
mod reference;
mod resource_fifo;
mod standalone_operations {
    use super::domain::ExecutionId;
    use proteus_contracts::{
        app_protocol::execution::{ExecutionReportPublished, ExecutionResult},
        record_store::AggregateResult,
    };
    use std::{
        path::{Path, PathBuf},
        sync::{Arc, Mutex},
    };

    mod reports;
    struct StandaloneOperationsConfig {
        root: PathBuf,
    }
    #[derive(Default)]
    struct Observers(Mutex<Vec<(uuid::Uuid, u32)>>);
    impl Observers {
        fn publish(&self, make: impl FnOnce() -> ExecutionReportPublished) {
            let event = make();
            self.0.lock().unwrap().push((event.report_id, event.count));
        }
    }
    struct Generation {
        settings: StandaloneOperationsConfig,
        observers: Observers,
        reads: Mutex<Vec<ExecutionId>>,
        fault: Mutex<Option<(ExecutionId, u8)>>,
    }
    async fn read(
        g: Option<Arc<Generation>>,
        _: Option<&Path>,
        id: ExecutionId,
    ) -> Result<Option<ExecutionResult>, OperationError> {
        let g = g.unwrap();
        g.reads.lock().unwrap().push(id);
        if let Some((fail, kind)) = *g.fault.lock().unwrap()
            && id == fail
        {
            return match kind {
                0 => Ok(None),
                1 => Ok(Some(ExecutionResult::Pending { execution_id: id })),
                _ => Err(OperationError::Disabled),
            };
        }
        let v = (id.into_uuid().as_u128() % 125) as i32 - 61;
        Ok(Some(ExecutionResult::Completed {
            execution_id: id,
            result: AggregateResult {
                count: 1,
                sum: i64::from(v),
                min: v,
                max: v,
            },
        }))
    }
    include!("error.rs");
    mod unix {
        use super::*;
        use crate::reference::physical_config_path;
        use anyhow::Context;
        use std::{fs, io::ErrorKind};
        include!("paths.rs");
    }
}
