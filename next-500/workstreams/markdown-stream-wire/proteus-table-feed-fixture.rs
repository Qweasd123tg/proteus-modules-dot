// Included only in the isolated copy of crates/tui/tests/all/perf.rs.
#[test]
#[ignore = "isolated Markdown table performance comparison"]
fn stream_markdown_table() {
    let chunk = std::env::var("PROTEUS_LAB_TABLE_CHUNK")
        .map(|n| n.parse::<usize>().expect("positive scalar count")).unwrap_or(31);
    assert!(matches!(chunk, 7 | 31));
    let h = mount(Server::new().short(), support::session_route(SHORT), 100, 38);
    let tui = h.tui.clone();
    wait_tail(&h, SHORT, 20);
    settle(&h.app);
    let source = (0..128).fold("| Grüß | center | tail |\n| :--- | :---: | ---: |\n".to_owned(), |mut text,i| {
        use std::fmt::Write;
        writeln!(text,"| é-{i:03} | [url](https://example.invalid) | **result-{i:03}** |").unwrap();
        text
    });
    let mut seq = 0;
    let mut event = |kind: &str, mut data: Value| {
        seq += 1;
        data["sessionID"] = json!(SHORT);
        data["assistantMessageID"] = json!("msg_markdown_table");
        json!({
            "id": format!("lab_table_{seq}"), "created": 10_000 + seq, "type": kind,
            "durable": { "aggregateID": SHORT, "seq": seq, "version": 1 },
            "data": data
        })
        .to_string()
    };
    let mut batches = vec![vec![
        event("session.step.started",
            json!({ "agent": "build", "model": { "providerID": "provider-0", "id": "model-0-0" }, "started": 1 })),
        event("session.text.started", json!({ "ordinal": 0 })),
    ]];
    let cuts: Vec<_> = source.char_indices().step_by(chunk).map(|(i,_)| i)
        .chain(std::iter::once(source.len())).collect();
    for cut in cuts.windows(2) {
        batches.push(vec![event("session.text.delta",
            json!({ "ordinal": 0, "delta": &source[cut[0]..cut[1]] }))]);
    }
    // Capture a live frame before marking the source complete as well as the final frame.
    let live_count = batches.len();
    batches.push(vec![
        event("session.text.ended", json!({ "ordinal": 0, "text": &source })),
        event("session.step.ended", json!({"finish":"stop","cost":0,
            "tokens":{"input":10,"output":20,"reasoning":0,"cache":{"read":0,"write":0}}})),
    ]);
    let wanted = tui.data.remote().wanted();
    let probe = Probe::start();
    let mut frames = 0;
    let mut live = None;
    connected(batches, |batch| read(batch, &wanted), |mut batch| {
        tui.data.apply_payloads(&mut batch);
        assert!(h.app.wait_until(WAIT, || tui.synced()), "store never settled");
        frame(&h.app);
        frames += 1;
        if frames == live_count { live = Some(h.app.text()); }
    });
    settle(&h.app);
    probe.finish("stream_markdown_table", frames as u64);
    assert_eq!(frames, live_count + 1);
    let final_screen = h.app.text();
    for (label, screen) in [("live",live.unwrap()),("final",final_screen)] {
        assert!(screen.contains("result-127"), "{label} did not show final table row:\n{screen}");
    }
}
