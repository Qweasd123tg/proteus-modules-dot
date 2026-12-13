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
            state
                .transcript
                .cursor
                .as_ref()
                .map_or(0, |cursor| cursor.before)
                + state.transcript.rows.len(),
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
    // Root-only: exercise large resident slices, locked model/idle snapshots,
    // archived overlap, and the absence of a lookahead row after end.
    #[tokio::test]
    async fn resident_tail() {
        for (n, tail, qs, limit) in [
            (50000, 50000, "", 1),
            (50000, 50000, "", 100),
            (50000, 50000, "cursor=da_50000", 1),
            (50000, 50, "", 1),
            (50000, 50, "", 100),
            (50000, 50, "order=asc", 100),
            (12, 12, "cursor=db_11", 1),
            (12, 1, "cursor=db_11", 1),
            (12, 2, "cursor=db_11", 1),
            (12, 0, "cursor=aa_10", 2),
            (11, 11, "", 1),
            (11, 10, "", 1),
        ] {
            run(n, tail, qs, limit, "regular").await;
        }
    }

    async fn respond(
        listener: &TcpListener,
        requests: &mut Vec<String>,
        url: String,
        status: &str,
        reply: Value,
    ) {
        let (tcp, _) = tokio::time::timeout(std::time::Duration::from_secs(5), listener.accept())
            .await
            .unwrap()
            .unwrap();
        let mut socket = BufReader::new(tcp);
        let mut first = String::new();
        socket.read_line(&mut first).await.unwrap();
        assert_eq!(first, format!("GET {url} HTTP/1.1\r\n"));
        requests.push(url);
        let mut line = String::new();
        loop {
            line.clear();
            assert_ne!(socket.read_line(&mut line).await.unwrap(), 0);
            if line == "\r\n" {
                break;
            }
        }
        let reply = reply.to_string();
        let response = format!(
            "HTTP/1.1 {status}\r\nContent-Type: application/json\r\nConnection: close\r\nContent-Length: {}\r\n\r\n{reply}",
            reply.len()
        );
        socket
            .get_mut()
            .write_all(response.as_bytes())
            .await
            .unwrap();
    }

    async fn child_case(
        n: usize,
        offered: usize,
        qs: &'static str,
        limit: usize,
        mode: &'static str,
    ) {
        let listener = TcpListener::bind(("127.0.0.1", 0)).await.unwrap();
        let api = Client::new(listener.local_addr().unwrap(), "synthetic".into());
        let identity = Uuid::from_u128(54);
        let links = crate::children::Children::default();
        let alias = links
            .remember(
                "ses_home",
                AppSubagentSession {
                    session_id: identity,
                    session_dir: "/a b".into(),
                },
                "Read only",
            )
            .unwrap();
        let child = links.get(&alias).unwrap();
        let server = tokio::spawn(async move {
            let mut requests = Vec::new();
            let assigned = if mode == "foreign" {
                Uuid::from_u128(55)
            } else {
                identity
            };
            let dir = if mode == "rebind" { "/other" } else { "/a b" };
            let context = json!({
                "session_id":assigned,"session_dir":dir,"workspace_path":"/project",
                "history":{"messages":2,"user_messages":2,"assistant_messages":0,
                    "system_messages":0,"tool_results":0,"estimated_tokens":1},
                "tools":{"requested":0,"finished":0,"failed":0,"names":[]},"diagnostics":[]
            });
            respond(
                &listener,
                &mut requests,
                "/context?session_dir=%2Fa%20b".into(),
                "200 OK",
                context,
            )
            .await;
            if matches!(mode, "foreign" | "rebind") {
                return requests;
            }
            let latest = format!("/history/page?session_dir=%2Fa%20b&limit={limit}");
            if mode == "limit" {
                respond(
                    &listener,
                    &mut requests,
                    latest,
                    "400 Bad Request",
                    json!({"error":"history page limit must be between 1 and 100"}),
                )
                .await;
                return requests;
            }
            let base = n.saturating_sub(limit.min(offered));
            let reported_total = if mode == "bad_latest" { n + 1 } else { n };
            let page = json!({"revision":"r/3","start":base,"total":reported_total,
                    "messages":(base..n).map(row).collect::<Vec<_>>(),
                    "base":{"revision":"r/2","common_prefix":base}});
            respond(&listener, &mut requests, latest, "200 OK", page).await;
            if matches!(mode, "bad_latest" | "syntax" | "direction") {
                return requests;
            }
            let window = history::Window::new(qs, n, limit).unwrap();
            let mut before = window.end.min(base);
            let mut count = 0;
            while before > window.start {
                let url = format!(
                    "/history/page?session_dir=%2Fa%20b&revision=r%2F3&before={before}&limit=100"
                );
                let mut start = before.saturating_sub([3, 100, 7, 18][count % 4]);
                let mut revision = "r/3";
                let mut messages = (start..before).map(row).collect::<Vec<_>>();
                let bad = count == 1 && mode != "regular";
                if bad {
                    match mode {
                        "revision" => revision = "r/4",
                        "gap" => {
                            messages.pop();
                        }
                        "empty" => {
                            start = before;
                            messages.clear();
                        }
                        "overlap" => start += 1,
                        "http" => {
                            respond(
                                &listener,
                                &mut requests,
                                url,
                                "409 Conflict",
                                json!({"error":"changed"}),
                            )
                            .await;
                            return requests;
                        }
                        _ => unreachable!(),
                    }
                }
                let page = json!({"revision":revision,"start":start,"total":n,"messages":messages});
                respond(&listener, &mut requests, url, "200 OK", page).await;
                if bad {
                    return requests;
                }
                count += 1;
                before = start;
            }
            requests
        });
        let result = child
            .read(
                &api,
                &links,
                &alias,
                &["message"],
                qs,
                json!({"id":"sample"}),
            )
            .await;
        let requests = server.await.unwrap();
        let result = match result {
            Ok(Some(value)) => {
                assert_eq!(mode, "regular");
                let window = history::Window::new(qs, n, limit).unwrap();
                let actual = value["data"]
                    .as_array()
                    .unwrap()
                    .iter()
                    .filter(|r| r["type"] != "idle")
                    .count();
                assert_eq!(actual, window.end - window.start);
                assert!(!value.to_string().contains("/same/session"));
                digest(&value)
            }
            Ok(None) => panic!("missing child response"),
            Err(err) => {
                let expected = match mode {
                    "foreign" | "rebind" => "Изменилась привязка чата субагента",
                    "syntax" => "Некорректная позиция в истории",
                    "direction" => "Некорректное направление",
                    "bad_latest" => "Получена неполная история субагента",
                    "revision" | "empty" | "overlap" | "gap" => {
                        "получена несогласованная страница истории"
                    }
                    "limit" => "400 Bad Request · history page limit must be between 1 and 100",
                    "http" => "409 Conflict · changed",
                    _ => panic!("unexpected child error: {err}"),
                };
                assert_eq!(err.to_string(), expected);
                err.to_string()
            }
        };
        println!(
            "CHILD {n} {offered} {qs} {mode} {} {} {result} {}",
            requests.len(),
            digest(&json!(requests)),
            links.arch19_dump()
        );
    }
    #[tokio::test]
    async fn children() {
        for n in [0, 1, 2, 117, 504] {
            for offered in [0, 1, 17, 500] {
                for (qs, limit) in [
                    ("", 100),
                    ("limit=1", 1),
                    ("limit=200", 200),
                    ("limit=9999&order=asc", 200),
                    ("cursor=db_2&limit=1", 1),
                    ("cursor=aa_5&limit=60", 60),
                    ("cursor=ab_305&limit=200", 200),
                    ("cursor=da_99&limit=7", 7),
                    ("cursor=aa_9999&limit=99", 99),
                    ("cursor=ab_0&limit=0", 1),
                    ("limit=oops&order=asc", 100),
                ] {
                    child_case(n, offered, qs, limit, "regular").await;
                }
            }
        }
        for mode in [
            "foreign",
            "rebind",
            "bad_latest",
            "revision",
            "gap",
            "empty",
            "overlap",
            "http",
        ] {
            child_case(501, 1, "order=asc&limit=100", 100, mode).await;
        }
        child_case(501, 1, "cursor=bad", 100, "syntax").await;
        child_case(501, 1, "cursor=zz_3", 100, "direction").await;
        child_case(501, 1, "cursor=bad&limit=200", 200, "limit").await;
    }
}
