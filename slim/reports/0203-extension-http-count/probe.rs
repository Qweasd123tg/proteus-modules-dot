#[cfg(test)]
mod arch49 {
    use super::*;
    const TIMEOUT: Duration = Duration::from_secs(10);

    // Keep the real worker/Slot/Transfer path, replacing only the I/O closure.
    fn consume<T>(transfer: &Transfer<T>) -> Result<T> {
        let reply = transfer.response.recv_timeout(TIMEOUT).unwrap();
        let cap = Instant::now() + TIMEOUT;
        while IN_FLIGHT.load(Ordering::Acquire) != 0 {
            assert!(Instant::now() < cap, "in-flight worker did not finish");
            std::thread::yield_now();
        }
        reply
    }

    fn measured(input: Value) -> (Value, usize) {
        let transfer = ReadTransfer::start_read(move || {
            assert_eq!(std::thread::current().name(), Some("extension-http"));
            Ok(input)
        })
        .unwrap()
        .unwrap();
        consume(&transfer).unwrap()
    }

    fn key(path: &str) -> ReadKey {
        ReadKey {
            revision: None,
            inspector: false,
            session: None,
            workspace: None,
            path: path.to_owned(),
            query: Vec::new(),
        }
    }
    fn string_of_encoded_len(bytes: usize) -> Value {
        Value::String("a".repeat(bytes - 2))
    }

    #[test]
    fn exact_sizes() {
        let values = [
            Value::Null,
            Value::Bool(false),
            Value::Bool(true),
            serde_json::json!(i64::MIN),
            serde_json::json!(u64::MAX),
            serde_json::json!(0.375),
            serde_json::json!(1.25e-200),
            serde_json::json!(""),
            serde_json::json!([]),
            serde_json::json!({}),
            serde_json::json!("Русский / ☺️ 🦀 日本\n"),
            serde_json::json!({"\\\"\u{0}": ["\r\n\t\u{1f}",{"m":"Привет"}],"a":false}),
            Value::String((0..=127).map(char::from).collect()),
            Value::String("\n\r\t\\🧵".repeat(4096)),
        ];
        let mut sizes = vec![];
        for v in values {
            let expected = serde_json::to_vec(&v).unwrap();
            let (actual, count) = measured(v);
            assert_eq!(count, expected.len());
            assert_eq!(serde_json::to_vec(&actual).unwrap(), expected);
            sizes.push(count);
        }
        println!("ARCH49 exact sizes={sizes:?}");
    }

    #[test]
    fn exact_budget_and_overflow() {
        for retained in [0, MAX_CACHED_BYTES / 2] {
            for delta in [-1isize, 0, 1] {
                let n = (MAX_CACHED_BYTES - retained)
                    .checked_add_signed(delta)
                    .unwrap();
                let new = measured(string_of_encoded_len(n));
                assert_eq!(new.1, n, "worker must not implement cache admission");
                let mut reads = Reads::default();
                if retained != 0 {
                    let old = measured(string_of_encoded_len(retained));
                    reads.requests.insert(
                        key("old"),
                        ReadEntry::Cached {
                            deadline: Instant::now() + TIMEOUT,
                            bytes: old.1,
                            result: Ok(Arc::new(old.0)),
                        },
                    );
                }
                let (tx, rx) = mpsc::sync_channel(1);
                tx.send(Ok(new)).unwrap();
                let pending = Transfer {
                    response: rx,
                    discarded: Arc::new(AtomicBool::new(false)),
                };
                let wake = Wake::default();
                reads
                    .waiting_views
                    .insert("only".to_owned(), vec![Arc::clone(&wake)]);
                reads
                    .requests
                    .insert(key("new"), ReadEntry::Pending(pending, wake));
                let start = Instant::now();
                assert!(reads.tick(|_, _| true));
                let end = Instant::now();
                assert_eq!(reads.ready_views(), vec!["only"]);
                assert!(reads.ready_views().is_empty());
                assert!(!reads.pending());
                let ReadEntry::Cached {
                    bytes,
                    result,
                    deadline,
                } = &reads.requests[&key("new")]
                else {
                    panic!()
                };
                assert!(*deadline >= start + Duration::from_secs(1));
                assert!(*deadline <= end + Duration::from_secs(1));
                if delta <= 0 {
                    assert_eq!(*bytes, n);
                    assert_eq!(result.as_ref().unwrap().as_str().unwrap().len() + 2, n);
                } else {
                    assert_eq!(*bytes, 0);
                    assert_eq!(
                        result.as_ref().unwrap_err().to_string(),
                        "HTTP-снимок превышает бюджет расширения"
                    );
                }
                if retained != 0 {
                    let ReadEntry::Cached { bytes, result, .. } = &reads.requests[&key("old")]
                    else {
                        panic!()
                    };
                    assert_eq!(*bytes, retained);
                    assert!(result.is_ok());
                }
                println!(
                    "ARCH49 retained={retained} length={n} charge={bytes} accepted={}",
                    result.is_ok()
                );
            }
        }
    }

    #[test]
    fn failures_and_single_transfer() {
        let error = ApiError {
            status: 409,
            message: "pending".into(),
        };
        let t = ReadTransfer::start_read(move || Err(error.into()))
            .unwrap()
            .unwrap();
        let e = consume(&t).unwrap_err();
        assert_eq!(e.downcast_ref::<ApiError>().unwrap().status, 409);
        assert_eq!(e.to_string(), "pending");
        let t = PendingHttp(
            Transfer::start(|| Ok(string_of_encoded_len(MAX_CACHED_BYTES + 1)))
                .unwrap()
                .unwrap(),
        );
        let response = consume(&t.0).unwrap();
        assert_eq!(response.as_str().unwrap().len() + 2, MAX_CACHED_BYTES + 1);
        let t = PendingHttp(
            Transfer::start(|| Err(anyhow!("write failed")))
                .unwrap()
                .unwrap(),
        );
        assert_eq!(consume(&t.0).unwrap_err().to_string(), "write failed");
        println!("ARCH49 GET_error=409 one_shot_oversize=ok one_shot_error=preserved");
    }
}
