#[cfg(test)]
mod arch133 {
    use super::*;
    use std::{
        io::{BufRead, BufReader, Read, Write},
        net::TcpListener,
    };
    #[test]
    fn prepared_wire() {
        let mut host = Host::default();
        let msg = host.prepare_get("/quota").err().unwrap().to_string();
        assert_eq!(msg, "сервер ещё не подключён");
        println!("AB disconnected: {msg}");
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let origin = format!("http://{}", listener.local_addr().unwrap());
        for (session, encoded) in [
            (None, ""),
            (Some(""), "session_dir="),
            (
                Some("/u ж+%?~&="),
                "session_dir=%2Fu%20%D0%B6%2B%25%3F~%26%3D",
            ),
        ] {
            for kind in ["quota", "read", "inspector", "post"] {
                for (code, body) in [
                    (200, r#"{"ok":[42, true]}"#),
                    (200, "!"),
                    (404, "nope"),
                    (409, r#"{"error":"later"}"#),
                ] {
                    host.server = Some(Server {
                        origin: origin.clone(),
                        token: "fixture".into(),
                    });
                    host.session = session.map(str::to_owned);
                    let query = [("z/x", "one two"), ("z/x", "+?%"), ("", "")];
                    let request: Box<dyn FnOnce() -> Result<Value> + Send + 'static> = match kind {
                        "quota" => Box::new(host.prepare_get("/model/quota").unwrap()),
                        "read" => Box::new(
                            host.prepare_http("/read", &query, None, None, false)
                                .unwrap(),
                        ),
                        "inspector" => Box::new(
                            host.prepare_http("/commit", &query, None, None, true)
                                .unwrap(),
                        ),
                        "post" => Box::new(
                            host.prepare_http(
                                "/post",
                                &[],
                                Some(serde_json::json!({"key":42})),
                                Some(Duration::from_secs(3)),
                                false,
                            )
                            .unwrap(),
                        ),
                        _ => unreachable!(),
                    };
                    host.server = None;
                    host.session = Some("/other".into());
                    listener.set_nonblocking(true).unwrap();
                    assert_eq!(
                        listener.accept().unwrap_err().kind(),
                        std::io::ErrorKind::WouldBlock
                    );
                    listener.set_nonblocking(false).unwrap();
                    let worker = std::thread::spawn(request);
                    let (mut stream, _) = listener.accept().unwrap();
                    stream
                        .set_read_timeout(Some(Duration::from_secs(3)))
                        .unwrap();
                    let mut reader = BufReader::new(&mut stream);
                    let mut wire = String::new();
                    while !wire.ends_with("\r\n\r\n") {
                        assert!(reader.read_line(&mut wire).unwrap() > 0);
                    }
                    let (path, params) = match kind {
                        "quota" => ("GET /model/quota", ""),
                        "read" => ("GET /read", "z%2Fx=one%20two&z%2Fx=%2B%3F%25&="),
                        "inspector" => ("GET /commit", "z%2Fx=one%20two&z%2Fx=%2B%3F%25&="),
                        "post" => ("POST /post", ""),
                        _ => unreachable!(),
                    };
                    let params = [params, encoded]
                        .into_iter()
                        .filter(|s| !s.is_empty())
                        .collect::<Vec<_>>()
                        .join("&");
                    let suffix = if params.is_empty() {
                        String::new()
                    } else {
                        format!("?{params}")
                    };
                    assert_eq!(
                        wire.lines().next().unwrap(),
                        format!("{path}{suffix} HTTP/1.1")
                    );
                    let headers = wire.to_ascii_lowercase();
                    assert!(headers.contains("authorization: bearer fixture\r\n"));
                    assert_eq!(
                        headers.contains("x-proteus-commit-view: inspector-v1\r\n"),
                        kind == "inspector"
                    );
                    if kind == "post" {
                        assert!(headers.contains("content-type: application/json\r\n"));
                        let mut b = [0; 10];
                        reader.read_exact(&mut b).unwrap();
                        assert_eq!(&b, br#"{"key":42}"#);
                    }
                    write!(stream,"HTTP/1.1 {code} fixture\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{body}",body.len()).unwrap();
                    let result = worker.join().unwrap();
                    match (code, body) {
                        (200, "!") => {
                            assert!(result.as_ref().unwrap_err().is::<serde_json::Error>())
                        }
                        (200, ..) => assert_eq!(
                            result.as_ref().unwrap(),
                            &serde_json::json!({"ok":[42,true]})
                        ),
                        _ => {
                            let err = result
                                .as_ref()
                                .unwrap_err()
                                .downcast_ref::<ApiError>()
                                .unwrap();
                            assert_eq!(err.status, code);
                            assert_eq!(err.message, if code == 404 { "HTTP 404" } else { "later" });
                        }
                    }
                    println!("AB {kind} {path}{suffix} {code} {result:?}");
                }
            }
        }
    }
}

#[cfg(test)]
#[test]
fn arch133_public_dispatch() {
    use std::{
        io::{BufRead, BufReader, Read, Write},
        net::TcpListener,
        time::Instant,
    };
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let origin = format!("http://{}", listener.local_addr().unwrap());
    let mut host = Host::default();
    host.session = Some("before /ж".to_owned());
    assert!(
        host.background_post("/unbound", serde_json::Value::Null, Duration::from_secs(2))
            .is_err()
    );
    assert!(host.deferred_commit_inspector("unbound").is_err());
    println!("AB two disconnected public routes rejected");
    host.server = Some(Server {
        origin: origin.clone(),
        token: "fixture".into(),
    });
    let get = host.prepare_get("/model/quota").unwrap();
    println!("SIZE {}", std::mem::size_of_val(&get));
    drop(get);
    for n in 0..8 {
        let path = format!("/dynamic/{n}");
        let pending = host
            .background_post(&path, serde_json::json!({"id":n}), Duration::from_secs(2))
            .unwrap();
        drop(path);
        host.session = Some("after".to_owned());
        host.server = None;
        let (mut stream, _) = listener.accept().unwrap();
        stream
            .set_read_timeout(Some(Duration::from_secs(2)))
            .unwrap();
        let mut reader = BufReader::new(&mut stream);
        let mut req = String::new();
        while !req.ends_with("\r\n\r\n") {
            assert!(reader.read_line(&mut req).unwrap() > 0);
        }
        assert_eq!(
            req.lines().next().unwrap(),
            format!("POST /dynamic/{n}?session_dir=before%20%2F%D0%B6 HTTP/1.1")
        );
        assert!(
            req.to_ascii_lowercase()
                .contains("authorization: bearer fixture\r\n")
        );
        let mut data = [0; 8];
        reader.read_exact(&mut data).unwrap();
        assert_eq!(String::from_utf8_lossy(&data), format!(r#"{{"id":{n}}}"#));
        write!(
            stream,
            "HTTP/1.1 200 OK\r\nContent-Length: 1\r\nConnection: close\r\n\r\n{n}"
        )
        .unwrap();
        let start = Instant::now();
        let response = loop {
            if let Some(value) = pending.try_result() {
                break value.unwrap();
            }
            assert!(start.elapsed() < Duration::from_secs(2));
            std::thread::yield_now();
        };
        assert_eq!(response, serde_json::json!(n));
        println!("AB public post {n} {response}");
        host.server = Some(Server {
            origin: origin.clone(),
            token: "fixture".into(),
        });
        host.session = Some("before /ж".to_owned());
        let other = listener.try_clone().unwrap();
        let server = std::thread::spawn(move || {
            let (mut stream, _) = other.accept().unwrap();
            stream
                .set_read_timeout(Some(Duration::from_secs(2)))
                .unwrap();
            let mut reader = BufReader::new(&mut stream);
            let mut req = String::new();
            while !req.ends_with("\r\n\r\n") {
                assert!(reader.read_line(&mut req).unwrap() > 0);
            }
            assert_eq!(
                req.lines().next().unwrap(),
                format!(
                    "GET /workspace/commit?hash=ab%20%2B%2F{n}&session_dir=before%20%2F%D0%B6 HTTP/1.1"
                )
            );
            assert!(
                req.to_ascii_lowercase()
                    .contains("x-proteus-commit-view: inspector-v1\r\n")
            );
            assert!(
                req.to_ascii_lowercase()
                    .contains("authorization: bearer fixture\r\n")
            );
            write!(
                stream,
                "HTTP/1.1 200 OK\r\nContent-Length: 1\r\nConnection: close\r\n\r\n{n}"
            )
            .unwrap();
        });
        let summary = host
            .deferred_commit_inspector(&format!("ab +/{n}"))
            .unwrap();
        assert_eq!(summary, serde_json::json!(n));
        server.join().unwrap();
        println!("AB public inspector {n} {summary}");
    }
}
