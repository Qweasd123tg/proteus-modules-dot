// Appended only in throw-away test trees. See contract.py.
#[test]
fn arch137_amend_contract() {
    use crate::AmendDraft;
    const OID: &str = "abc1234000000000000000000000000000000000";
    const OTHER: &str = "abc1234fffffffffffffffffffffffffffffffff";
    let mut output = std::io::BufWriter::new(std::fs::File::create(
        std::env::var_os("ARCH137_OUT").unwrap()).unwrap());

    fn status(hash: Option<&str>) -> Value {
        let mut s = changes();
        s["entries"].as_array_mut().unwrap().pop();
        if let Some(sha) = hash {s["head"]["hash"]=json!(sha);}
        s
    }
    fn snapshot(g: &Git) -> Value {
        let enabled = ARCH137_ENABLED;
        #[allow(unreachable_patterns)]
        let phase = if !enabled {"off"} else {match g.draft {
            AmendDraft::Authored => "manual",
            AmendDraft::Ready => "ready",
            AmendDraft::Loading => "loading",
            AmendDraft::LegacyPrefill => "legacy",
            AmendDraft::Unavailable => "unavailable",
            _ => unreachable!("amend off while enabled")
        }};
        json!([phase, g.message.as_ref(),g.draft.wait(),g.error,g.mutation.is_some(),
            crate::panel::arch137_editor(g)])
    }
    let host = Host::default();
    for seed in 0..7 {
        // Every length-3 sequence of nine actions starting at each seed.
        for case in 0..729 {
            let mut g = Git::default();
            g.update(status(match seed {2=>None, 5=>Some("bad"),_=>Some(OID)}));
            let mut detail=reply("/workspace/commit");
            detail["patch"] = json!("");
            if seed==6 { detail["body"]=json!(""); }
            g.history_cache.insert_commit("abc1234",detail.clone());
            g.history_cache.insert_commit(OID,detail);
            match seed {
                0=>{},
                1=>{g.edit_message("manual"); g.toggle_amend(&host);},
                3=>{ARCH137_SET_LOADING},
                _=>g.toggle_amend(&host),
            }
            let initial = snapshot(&g);
            assert_eq!(initial[0],["off","manual","legacy","loading","ready","unavailable","ready"][seed]);
            let mut states = vec![];
            for action in [case/81,(case/9)%9,case%9] {
                match action {
                    0 => g.toggle_amend(&host),
                    1 => g.edit_message(&g.message.clone()),
                    2 => g.edit_message(""),
                    3 => g.edit_message(" \t "),
                    4 => g.edit_message("новая правка 👋"),
                    5 => g.edit_message("Last\n\nBody"),
                    6 => {let mut s = status(Some(OID));s["refs_revision"]=json!("new");g.update(s)},
                    7 => g.update(status(Some(OTHER))),
                    8 => g.continue_amend(&host),
                    _ => unreachable!()
                }
                states.push(snapshot(&g));
            }
            writeln!(output,"{}",json!(["path",seed,case,states])).unwrap();
        }
    }
    let mut fake=Fake::new();
    // Distinct mode, status, failed lookup, invalid response, empty body, malformed hash.
    for head in [None,Some("bad"),Some(OID),Some("abc1234000000000000000000000000000000000000000000000000000000000")] {
        for variant in 0..6 {
            fake.calls.lock().unwrap().clear();
            fake.git=Git::default();
            fake.git.update(status(head));
            let mut data = reply("/workspace/commit");
            data["patch"]=json!("");
            data["hash"]=json!(head.unwrap_or(OID));
            match variant {
                1 => data["body"]=json!(""),
                2 => data["body"]=Value::Null,
                3 => data["hash"]=json!(OTHER),
                4 => data["summary"]=json!("Тест"),
                _ => {}
            }
            fake.host.invalidate_http_reads();
            fake.responses.lock().unwrap().insert("/workspace/commit".into(),data);
            fake.fail.store(variant==5, Ordering::SeqCst);
            fake.act("amend", Value::Null);
            let on = snapshot(&fake.git);
            fake.act("amend", Value::Null);
            writeln!(output,"{}",json!(["prefill",head,variant,on,snapshot(&fake.git),
                *fake.calls.lock().unwrap()])).unwrap();
        }
    }
    fake.responses.lock().unwrap().insert("/workspace/commit".into(),reply("/workspace/commit"));
    for fail in [false,true] {
        for initial_amend in [false,true] {
            for flags in 0..4 {
                for event in 0..8 {
                    fake.calls.lock().unwrap().clear();
                    fake.fail.store(fail,Ordering::SeqCst);
                    fake.git=Git::default();
                    fake.git.update(status(Some(OID)));
                    fake.git.signoff = flags & 1 != 0;
                    fake.git.no_verify = flags & 2 != 0;
                    fake.git.edit_message("initial");
                    if initial_amend { fake.git.toggle_amend(&fake.host); }
                    let before=snapshot(&fake.git);
                    fake.git.commit(&fake.host,None);
                    assert!(fake.git.mutation.is_some());
                    match event {
                        0=>{},
                        1=>fake.git.edit_message("initial"),
                        2=>fake.git.edit_message("second"),
                        3=>{fake.git.edit_message("other");fake.git.edit_message("initial")},
                        4=>fake.git.toggle_amend(&fake.host),
                        5=>{fake.git.toggle_amend(&fake.host);fake.git.toggle_amend(&fake.host)},
                        6=>fake.git.edit_message(""),
                        _=>fake.git.update(status(Some(OTHER)))
                    }
                    let pending=snapshot(&fake.git);
                    assert_eq!(fake.finish_mutation(), !fail);
                    assert_eq!(fake.last().1["amend"],initial_amend);
                    writeln!(output,"{}",json!(["receipt",fail,initial_amend,flags,event,before,pending,
                        snapshot(&fake.git), *fake.calls.lock().unwrap()])).unwrap();
                }
            }
        }
    }
    output.flush().unwrap();
}
