//! Test-only link seam. The emitter is exact; the admission type is a closed
//! in-memory fixture. No Desktop/GPUI, real user paths, Core, or HTTP.
use serde_json::json;
use std::path::{Path, PathBuf};

mod launch {
    pub(crate) mod early {
        use std::path::{Path, PathBuf};

        #[derive(Clone, Copy, Debug, Eq, PartialEq)]
        pub(crate) enum RequestedPass {
            ConfirmOnly,
            WriteOnce,
        }

        pub(crate) struct OwnedPairedFixture {
            pub(crate) root: PathBuf,
            pub(crate) pass: RequestedPass,
        }

        impl OwnedPairedFixture {
            pub(crate) fn root(&self) -> &Path {
                &self.root
            }
            pub(crate) fn logical_window(&self) -> uuid::Uuid {
                uuid::Uuid::from_u128(0xe810)
            }
            pub(crate) fn requested_pass(&self) -> RequestedPass {
                self.pass
            }
        }
    }
}

#[path = "../pr11e2e81-recorder/synthetic_trace.rs"]
mod synthetic_trace;
use launch::early::{OwnedPairedFixture, RequestedPass};
use synthetic_trace::{activate, finish, record};

fn main() {
    let args: Vec<_> = std::env::args().skip(1).collect();
    assert_eq!(args.len(), 1);
    assert!(Path::new(".").join("e81-test-root").is_dir());
    let fixture = OwnedPairedFixture {
        root: PathBuf::from(std::env::current_dir().unwrap()).join("e81-test-root"),
        pass: RequestedPass::ConfirmOnly,
    };
    activate(&fixture).expect("isolated emitter gate");
    let close = || json!({"logical_window": fixture.logical_window()});
    match args[0].as_str() {
        "valid" => {
            let _ = record("spawn", json!({"helper_pid": 81}));
            let _ = record(
                "listener_ready",
                json!({"helper_pid": 81, "origin": "http://127.0.0.1:4660"}),
            );
            let _ = record("close", close());
        }
        "unknown-kind" => {
            let _ = record("external_kernel_evidence", json!({}));
            let _ = record("close", close());
        }
        "line-cap" => {
            let _ = record("rendered_projection", json!({"padding": "é".repeat(2110)}));
            let _ = record("close", close());
        }
        "count-cap" => {
            for _ in 0..65 {
                let _ = record("close", close());
            }
        }
        _ => panic!("unknown synthetic test mode"),
    }
    finish(true);
}
