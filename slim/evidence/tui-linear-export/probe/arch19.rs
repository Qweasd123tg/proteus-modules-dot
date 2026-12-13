#[cfg(test)]
mod arch19 {
    use super::*;
    use proteus_contracts::app_protocol::{
        AppSessionSnapshot, AppSubagentSession, AppTranscriptBase, AppTranscriptCursor,
        AppTranscriptMessage as Row, AppTranscriptSubagent, AppTurnMetrics,
    };
    use tokio::{
        io::{AsyncBufReadExt, AsyncWriteExt, BufReader},
        net::TcpListener,
    };
    use uuid::Uuid;
    fn row(i: usize) -> Row {
        let mut tx = Transcript::default();
        tx.user(
            format!("строка {i} 🦀 漢字 é\n{}", "x".repeat(i % 19)),
            vec![],
        );
        let mut row = tx.rows.pop().unwrap();
        row.role = [
            "user",
            "reasoning",
            "assistant",
            "assistant",
            "user",
            "system",
            "assistant",
        ][i % 7]
            .into();
        row.message_id = Some(Uuid::from_u128(1 + (i / 2 % 13) as u128));
        row.timestamp_ms = Some(i as i64 - 2);
        row.streaming = i % 23 == 3;
        if i % 19 == 5 {
            row.turn_metrics = Some(Box::new(AppTurnMetrics {
                models: vec![],
                output_tokens: Some(2),
                elapsed_ms: Some(111),
            }))
        }
        if i % 31 == 7 {
            row.role = "system".into();
            row.subagent = Some(AppTranscriptSubagent {
                child_thread_id: "thread".into(),
                role: "test".into(),
                description: Some(format!("task {i}")),
                session: Some(AppSubagentSession {
                    session_id: Uuid::from_u128(7),
                    session_dir: "/same/session".into(),
                }),
                status: "completed".into(),
                iterations: None,
                tools: vec![],
            })
        }
        row
    }
    fn snapshot(n: usize, base: usize) -> AppSessionSnapshot {
        AppSessionSnapshot {
            session_id: Uuid::from_u128(3),
            stream_id: "stream".into(),
            seq: 1,
            root_thread_id: None,
            transcript: (base..n).map(row).collect(),
            history: (base != 0).then(|| AppTranscriptCursor {
                revision: "r/3".into(),
                before: base,
                base: Some(AppTranscriptBase {
                    revision: "r/2".into(),
                    common_prefix: base,
                }),
            }),
            execution: Default::default(),
        }
    }
    fn digest(value: &Value) -> String {
        let v = serde_json::to_vec(value).unwrap();
        format!(
            "{}:{:?}",
            v.len(),
            ring::digest::digest(&ring::digest::SHA256, &v)
        )
    }
    async fn run(n: usize, tail: usize, qs: &str, limit: usize, mode: &'static str) {
        let base = n.saturating_sub(tail);
        let listener = TcpListener::bind(("127.0.0.1", 0)).await.unwrap();
        let api = Client::new(listener.local_addr().unwrap(), "synthetic".into());
        let mut chat = Chat::new(
            api,
            "/a b".into(),
            Output {
                children: Default::default(),
                id: "ses_one".into(),
                location: json!({}),
                tx: tokio::sync::broadcast::channel(4).0,
                sequence: Default::default(),
            },
            "project",
            &Arc::new(ConfigSummary::default()),
            None,
            true,
        );
        let state = chat.state.get_mut();
        state.created = 100;
        state.updated = 200;
        state.transcript.replace(snapshot(n, base));
        if tail % 2 == 0 {
            state.transcript.activity = Some("Ответ");
        }
        let chat = Arc::new(chat);
        let window = history::Window::new(qs, n, limit).unwrap();
        let server_chat = chat.clone();
        let server = tokio::spawn(async move {
            let mut before = base.min(window.end);
            let mut count = 0;
            while before > window.start {
                let (tcp, _) =
                    tokio::time::timeout(std::time::Duration::from_secs(12), listener.accept())
                        .await
                        .unwrap()
                        .unwrap();
                let mut socket = BufReader::new(tcp);
                let mut first = String::new();
                socket.read_line(&mut first).await.unwrap();
                assert_eq!(
                    first,
                    format!(
                        "GET /history/page?session_dir=%2Fa%20b&revision=r%2F3&before={before}&limit=100 HTTP/1.1\r\n"
                    )
                );
                let mut line = String::new();
                loop {
                    line.clear();
                    assert_ne!(socket.read_line(&mut line).await.unwrap(), 0);
                    if line == "\r\n" {
                        break;
                    }
                }
                {
                    let mut state = server_chat
                        .state
                        .try_lock()
                        .expect("no session lock during HTTP");
                    if mode == "replace" && count == 0 {
                        state.transcript.replace(snapshot(3, 0));
                    }
                }
                let mut start = before.saturating_sub(if mode == "short" {
                    [7, 77, 4, 25][count % 4]
                } else {
                    100
                });
                let mut rev = "r/3";
                let mut out = (start..before).map(row).collect::<Vec<_>>();
                let bad = count == 1 && matches!(mode, "revision" | "gap" | "empty" | "overlap");
                if bad {
                    match mode {
                        "revision" => rev = "r/4",
                        "gap" => {
                            out.pop();
                        }
                        "empty" => {
                            start = before;
                            out.clear();
                        }
                        "overlap" => start += 1,
                        _ => unreachable!(),
                    }
                }
                let reply =
                    serde_json::to_string(&proteus_contracts::app_protocol::AppTranscriptPage {
                        revision: rev.into(),
                        start,
                        total: n,
                        messages: out,
                        base: None,
                    })
                    .unwrap();
                let response = format!(
                    "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nConnection: close\r\nContent-Length: {}\r\n\r\n{reply}",
                    reply.len()
                );
                socket
                    .get_mut()
                    .write_all(response.as_bytes())
                    .await
                    .unwrap();
                count += 1;
                if bad {
                    break;
                }
                before = start;
            }
            count
        });
        let result = if limit == usize::MAX {
            chat.export().await
        } else {
            chat.page(qs, limit).await
        };
        let count = server.await.unwrap();
        let data = match result {
            Ok(value) => {
                assert!(!matches!(mode, "revision" | "gap" | "empty" | "overlap"));
                let array = if limit == usize::MAX {
                    &value["data"]["messages"]
                } else {
                    &value["data"]
                };
                let nums = array
                    .as_array()
                    .unwrap()
                    .iter()
                    .filter(|m| m["type"] != "idle")
                    .count();
                assert_eq!(nums, window.end - window.start);
                if limit == usize::MAX && n > 0 {
                    assert_eq!(array[0]["text"], row(0).text);
                }
                digest(&value)
            }
            Err(e) => {
                assert!(matches!(mode, "revision" | "gap" | "empty" | "overlap"));
                assert!(e.to_string().contains("несогласованная"));
                e.to_string()
            }
        };
        let state = chat.state.lock().await;
        assert_eq!(
            history::total(&state.transcript),
            if mode == "replace" { 3 } else { n }
        );
        println!(
            "AB {n} {tail} {qs} {limit} {mode} {count} {data} {}",
            chat.output.children.arch19_dump()
        );
    }

    #[tokio::test]
    async fn diff() {
        for n in [0, 1, 2, 17, 99, 100, 101, 203, 401] {
            for tail in [0, 1, 100, 500] {
                for (qs, limit) in [
                    ("", 100),
                    ("order=asc", 200),
                    ("cursor=db_2", 1),
                    ("cursor=db_199", 150),
                    ("cursor=ab_305", 200),
                    ("cursor=aa_5", 171),
                    ("cursor=da_99", 7),
                    ("cursor=aa_9999", 7),
                    ("", usize::MAX),
                ] {
                    run(n, tail, qs, limit, "regular").await;
                }
            }
        }
        for mode in ["short", "revision", "empty", "gap", "overlap", "replace"] {
            run(502, 100, "", usize::MAX, mode).await;
        }
    }
    #[tokio::test]
    async fn large() {
        run(50000, 100, "", usize::MAX, "regular").await;
    }
}
