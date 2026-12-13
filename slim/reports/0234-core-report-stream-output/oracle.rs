use super::*;
use crate::standalone_operations::StandaloneOperationsConfig;
use std::{fs, sync::Mutex};

fn request(id: u128, n: usize) -> CreateExecutionReport {
    CreateExecutionReport {
        report_id: Uuid::from_u128(id),
        execution_ids: (1..=n)
            .map(|i| ExecutionId::from_uuid(Uuid::from_u128(1000 * id + (i as u128))))
            .collect(),
    }
}
fn generation(root: &Path) -> Arc<Generation> {
    Arc::new(Generation {
        settings: StandaloneOperationsConfig {
            root: root.to_owned(),
        },
        observers: Default::default(),
        reads: Mutex::default(),
        fault: Mutex::default(),
    })
}
fn stream(g: &Arc<Generation>, r: &CreateExecutionReport) -> ReportStream {
    ReportStream::start(Some(g.clone()), None, r.clone()).unwrap()
}
fn label(res: Result<ReportStream, OperationError>) -> String {
    match res {
        Ok(_) => panic!("unexpected accepted stream"),
        Err(OperationError::Unavailable(e)) => format!("unavailable {e}"),
        Err(e) => format!("{e:?}"),
    }
}
fn emit(case: &str, id: u128, frames: &[Update], reads: usize, pubs: usize) {
    let raw = serde_json::to_vec(frames).unwrap();
    println!(
        "TRACE {case} {id} {} {} {} {}",
        frames.len(),
        reads,
        pubs,
        crate::digest_hex::sha256(&raw)
    );
}
async fn next(s: &mut ReportStream) -> Update {
    tokio::time::timeout(std::time::Duration::from_secs(3), s.next())
        .await
        .unwrap()
        .unwrap()
}
async fn eof(s: &mut ReportStream) {
    assert_eq!(s.next().await, None);
    assert_eq!(s.next().await, None);
}
#[tokio::test]
async fn immutable_report_reopen_emits_identical_rows_once() {
    let tmp = tempfile::tempdir().unwrap();
    let root = tmp.path();
    fs::set_permissions(root, crate::aggregate_execution::private_permissions()).unwrap();
    let g = generation(root);
    let mut retained = 0;
    let mut reserved = 0;
    for n in 1usize..=64 {
        let id = n as u128;
        let r = request(id, n);
        let before = g.observers.0.lock().unwrap().len();
        let mut a = stream(&g, &r);
        // No frame delivered yet: dropping one outstanding next() must not finish the stream.
        fn check_send<T: Send>(_: T) {}
        check_send(a.next());
        assert!(futures_util::poll!(std::pin::pin!(a.next())).is_pending());
        if n == 1 {
            println!(
                "SIZES stream={} next={} row={}",
                std::mem::size_of::<ReportStream>(),
                std::mem::size_of_val(&a.next()),
                std::mem::size_of::<Row>()
            );
        }
        let mut output = vec![];
        for expected in &r.execution_ids {
            let row = next(&mut a).await;
            assert!(matches!(&row,Update::Row{row} if row.execution_id==*expected));
            output.push(row);
        }
        assert!(get(Some(g.clone()), None, r.report_id).unwrap().is_none());
        assert_eq!(g.observers.0.lock().unwrap().len(), before);
        assert_eq!(held(&a).0, n);
        let terminal = next(&mut a).await;
        let saved = get(Some(g.clone()), None, r.report_id).unwrap().unwrap();
        assert_eq!(saved.rows.len(), n);
        assert_eq!(
            terminal,
            Update::Completed {
                report_id: r.report_id,
                count: n as u32,
                sha256: saved.sha256
            }
        );
        output.push(terminal);
        eof(&mut a).await;
        drop(a);
        assert_eq!(
            g.observers.0.lock().unwrap()[before..],
            [(r.report_id, n as u32)]
        );
        assert_eq!(*g.reads.lock().unwrap(), r.execution_ids);
        g.reads.lock().unwrap().clear();
        emit("created", id, &output, n, 1);
        let reopened = generation(root);
        *reopened.fault.lock().unwrap() = Some((r.execution_ids[0], 2));
        let mut b = stream(&reopened, &r);
        assert!(futures_util::poll!(std::pin::pin!(b.next())).is_pending());
        let mut replay = vec![];
        for _ in 0..n {
            replay.push(next(&mut b).await);
        }
        let (len, capacity) = held(&b);
        retained += len;
        reserved += capacity * std::mem::size_of::<Row>();
        if n == 64 {
            println!(
                "REPLAY_64 slots={len} capacity_bytes={}",
                capacity * std::mem::size_of::<Row>()
            );
        }
        replay.push(next(&mut b).await);
        eof(&mut b).await;
        assert_eq!(output, replay);
        assert!(reopened.reads.lock().unwrap().is_empty());
        assert!(reopened.observers.0.lock().unwrap().is_empty());
        emit("existing", id, &replay, 0, 0);
        let mut different = r.clone();
        if n > 1 {
            different.execution_ids.reverse();
        } else {
            different.execution_ids = request(555, 1).execution_ids;
        }
        let err = label(ReportStream::start(Some(reopened.clone()), None, different));
        assert_eq!(err, "Conflict");
        println!("TRACE conflict {n} {err}");
    }
    println!("REPLAY_ALL redundant_rows={retained} sum_of_capacity_bytes={reserved}");
}
#[tokio::test]
async fn failed_partial_close_and_race_have_one_outcome() {
    let tmp = tempfile::tempdir().unwrap();
    let root = tmp.path();
    fs::set_permissions(root, crate::aggregate_execution::private_permissions()).unwrap();
    let g = generation(root);
    for n in [1usize, 2, 7, 8, 9, 17, 64] {
        for position in std::collections::BTreeSet::from([0, n / 2, n - 1]) {
            for (kind, failure) in [
                (0, Failure::NotFound),
                (1, Failure::Pending),
                (2, Failure::Unavailable),
            ] {
                let id = 5000 + n as u128;
                let r = request(id, n);
                *g.fault.lock().unwrap() = Some((r.execution_ids[position], kind));
                let mut a = stream(&g, &r);
                let mut result = vec![];
                for _ in 0..=position {
                    result.push(next(&mut a).await);
                }
                eof(&mut a).await;
                assert_eq!(result.last(), Some(&Update::Failed { code: failure }));
                assert_eq!(g.reads.lock().unwrap().len(), position + 1);
                emit(
                    &format!("fail-{position}-{kind}"),
                    id,
                    &result,
                    position + 1,
                    0,
                );
                g.reads.lock().unwrap().clear();
                assert!(get(Some(g.clone()), None, r.report_id).unwrap().is_none());
            }
        }
        *g.fault.lock().unwrap() = None;
        for take in std::collections::BTreeSet::from([0, n / 2, n]) {
            let id = 6000 + n as u128;
            let r = request(id, n);
            let mut a = stream(&g, &r);
            let mut result = vec![];
            for _ in 0..take {
                result.push(next(&mut a).await);
            }
            drop(a);
            tokio::task::yield_now().await;
            assert!(get(Some(g.clone()), None, r.report_id).unwrap().is_none());
            assert!(g.observers.0.lock().unwrap().is_empty());
            emit(
                &format!("drop-{take}"),
                id,
                &result,
                g.reads.lock().unwrap().len(),
                0,
            );
            g.reads.lock().unwrap().clear();
        }
    }
    for different in [false, true] {
        let id = 7000 + u128::from(different);
        let req = request(id, 9);
        let mut alt = req.clone();
        if different {
            alt.execution_ids.reverse();
        }
        let mut a = stream(&g, &req);
        let mut b = stream(&g, &alt);
        for _ in 0..9 {
            assert!(matches!(next(&mut a).await, Update::Row { .. }));
            assert!(matches!(next(&mut b).await, Update::Row { .. }));
        }
        let first = next(&mut a).await;
        let second = next(&mut b).await;
        assert!(matches!(first, Update::Completed { .. }));
        if different {
            assert_eq!(
                second,
                Update::Failed {
                    code: Failure::Conflict
                }
            );
        } else {
            assert_eq!(first, second);
        }
        eof(&mut a).await;
        eof(&mut b).await;
        assert_eq!(*g.observers.0.lock().unwrap(), [(req.report_id, 9)]);
        emit(
            "racing",
            id,
            &[first, second],
            g.reads.lock().unwrap().len(),
            1,
        );
        g.reads.lock().unwrap().clear();
        g.observers.0.lock().unwrap().clear();
    }
    for r in [
        request(0, 1),
        request(1, 0),
        request(1, 65),
        CreateExecutionReport {
            report_id: Uuid::from_u128(1),
            execution_ids: vec![ExecutionId::from_uuid(Uuid::nil())],
        },
        CreateExecutionReport {
            report_id: Uuid::from_u128(2),
            execution_ids: vec![request(5, 1).execution_ids[0]; 2],
        },
    ] {
        let err = label(ReportStream::start(Some(g.clone()), None, r.clone()));
        assert!(err.starts_with("InvalidInput"));
        println!(
            "TRACE invalid {} {} {err}",
            r.report_id,
            r.execution_ids.len()
        );
    }
    let r = request(8000, 8);
    let mut active = (0..4).map(|_| stream(&g, &r)).collect::<Vec<_>>();
    let err = label(ReportStream::start(Some(g.clone()), None, r.clone()));
    assert!(err.contains("limit reached"));
    drop(active.pop());
    let mut next_stream = stream(&g, &r);
    assert!(next_stream.fifo.close().await);
    assert_eq!(
        next(&mut next_stream).await,
        Update::Failed {
            code: Failure::Unavailable
        }
    );
    eof(&mut next_stream).await;
    println!("TRACE limit {err}; closed once");
}
