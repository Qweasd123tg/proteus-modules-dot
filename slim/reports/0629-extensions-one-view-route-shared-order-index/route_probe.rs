// Install with seed.py in a disposable test copy only.
use super::*;
use std::io::Write;
struct Recorder;
impl Extension for Recorder {
    fn render(
        &mut self,
        host: &mut Host,
        view: &str,
        surface: Surface,
        argument: Option<&str>,
    ) -> Result {
        assert_eq!(host.surface(view), Some(surface));
        assert_eq!(host.argument(view), argument);
        if argument == Some("move") && surface == Surface::Document {
            host.retarget_document("move", "new")?;
            assert_eq!(argument, Some("move"));
            assert_eq!(host.argument(view), Some("new"));
        }
        if argument == Some("error") {
            bail!("fixture declined");
        }
        let source = host.content(view).map(|c| c.source.as_str());
        host.show(
            view,
            ui::text(format!("{surface:?}/{argument:?}/{source:?}")),
        );
        Ok(())
    }
    fn action(&mut self, host: &mut Host, _: &str, action: &str, _: &Value) -> Result {
        match action {
            "rename" => host.retarget_document("old", "renamed")?,
            "reject" => bail!("action refused"),
            _ => {}
        }
        Ok(())
    }
    fn closed(&mut self, host: &mut Host, view: &str) {
        host.send(
            json!({"type":"closedProbe", "view":view,"scope":host.current_context,
            "session":host.session,"metadata":state(host, view)}),
        );
    }
    fn session_changed(&mut self, host: &mut Host) {
        host.send(json!({"type":"sessionProbe","session":host.session}));
    }
}
fn state(h: &Host, v: &str) -> Value {
    json!([
        v,
        h.routes.get(v).map(|row| &row.context),
        h.view_session(v),
        h.sequence(v),
        format!("{:?}", h.surface(v)),
        h.argument(v),
        h.content(v)
            .map(|c| (&c.source, &c.language, &c.context, c.source_revision)),
        h.is_shown(v)
    ])
}
fn run(out: &mut impl Write, h: &mut Host, input: Value) {
    let result = h
        .handle(&mut Recorder, input.clone())
        .err()
        .map(|e| e.to_string());
    h.check_ownership();
    let mut ids = h.routes.keys().collect::<Vec<_>>();
    ids.sort();
    let rows = ids.into_iter().map(|id| state(h, id)).collect::<Vec<_>>();
    let frames = std::mem::take(&mut *h.sent.borrow_mut());
    let poll = h.poll_views().collect::<Vec<_>>();
    let doc = h.has_session_view(|s, a| s == Surface::Document && a == Some("old"));
    writeln!(out,"{}",json!({"in":input,"err":result,"session":h.session,"scope":h.current_context,"rows":rows,"poll":poll,"old":doc,"frames":frames})).unwrap();
}
fn render(
    view: &str,
    surface: &str,
    context: &str,
    session: &str,
    arg: &str,
    hidden: bool,
    ack: bool,
    k: usize,
) -> Value {
    let mut frame = json!({"type":"render","view":view,"surface":surface,"context":context,
                         "session_dir":session,"argument":arg,"hidden":hidden});
    if surface == "content" || surface == "preview" && k % 2 == 1 {
        frame["content"] = json!({"source":format!("src🦀:{k}"),"language":"md","source_revision":k,"context":[view,k]});
        if ack && surface == "content" {
            frame["render_request_id"] = json!(format!("request-{k}"));
        }
    }
    frame
}
#[test]
fn route_trace() {
    let mut out = std::io::BufWriter::new(
        std::fs::File::create(std::env::var("ROUTE_TRACE").unwrap()).unwrap(),
    );
    let surfaces = [
        "page", "panel", "document", "badge", "popup", "content", "preview",
    ];
    for ack in [false, true] {
        for (i, s) in surfaces.iter().enumerate() {
            for (j, t) in surfaces.iter().enumerate() {
                let mut h = seeded((i * 7 + j) as u64 + 49 * ack as u64);
                run(
                    &mut out,
                    &mut h,
                    json!({"type":"hello","protocol":1,"workspace":"/fixture","server":{"origin":"","token":""},
                                   "features":["documents.retarget.v1","surfaces.content.render_ack.v1"]}),
                );
                if ack {
                    run(
                        &mut out,
                        &mut h,
                        json!({"type":"enable_content_render_ack","nonce":"n"}),
                    );
                }
                for (ctx, session) in [("a", "/x"), ("b", "/x"), ("c", "/y")] {
                    run(
                        &mut out,
                        &mut h,
                        json!({"type":"session_snapshot","context":ctx,"session_dir":session,"state":{},"entries":[]}),
                    );
                }
                for (view, context, session) in [
                    ("z", "a", "/x"),
                    ("a", "a", "/x"),
                    ("文", "b", "/x"),
                    ("foreign", "c", "/y"),
                ] {
                    run(
                        &mut out,
                        &mut h,
                        render(view, "document", context, session, "old", false, ack, 0),
                    );
                }
                h.show("v", ui::text("before first mount"));
                run(
                    &mut out,
                    &mut h,
                    render("v", s, "a", "/x", "old", i % 2 == 1, ack, i),
                );
                run(
                    &mut out,
                    &mut h,
                    json!({"type":"action","view":"v","sequence":17,"action":"rename"}),
                );
                assert_eq!(h.argument("z"), Some("renamed"));
                assert_eq!(h.argument("文"), Some("renamed"));
                assert_eq!(h.argument("foreign"), Some("old"));
                run(
                    &mut out,
                    &mut h,
                    render("v", s, "a", "/x", "same", false, ack, i),
                );
                let p = h.argument("v").unwrap().as_ptr();
                let q = h.content("v").map(|c| c as *const _);
                run(
                    &mut out,
                    &mut h,
                    render("v", s, "a", "/x", "same", false, ack, i),
                );
                assert_eq!(p, h.argument("v").unwrap().as_ptr());
                assert_eq!(q, h.content("v").map(|c| c as *const _));
                for ctx in ["b", "b", "c", "missing", "a"] {
                    run(
                        &mut out,
                        &mut h,
                        json!({"type":"rehost","view":"v","context":ctx}),
                    );
                    assert_eq!(p, h.argument("v").unwrap().as_ptr());
                    assert_eq!(q, h.content("v").map(|c| c as *const _));
                    assert_eq!(h.sequence("v"), 17);
                }
                for arg in ["error", "move", "", "same"] {
                    run(
                        &mut out,
                        &mut h,
                        render("v", t, "b", "/x", arg, j % 2 == 1, ack, j),
                    );
                }
                for bad in [json!({}), json!({"language":"txt","source":0})] {
                    let mut msg = render("v", "content", "a", "/x", "wrong", false, ack, 99);
                    msg["content"] = bad;
                    let prior = state(&h, "v");
                    run(&mut out, &mut h, msg);
                    assert_eq!(state(&h, "v"), prior);
                }
                run(
                    &mut out,
                    &mut h,
                    json!({"type":"action","view":"v","sequence":u64::MAX,"action":"reject"}),
                );
                run(
                    &mut out,
                    &mut h,
                    json!({"type":"close_context","context":"b"}),
                );
                run(
                    &mut out,
                    &mut h,
                    json!({"type":"rehost","context":"a","view":"v"}),
                );
                run(
                    &mut out,
                    &mut h,
                    json!({"type":"context","session_dir":"/replacement","context":"a"}),
                );
                run(&mut out, &mut h, json!({"type":"close","view":"v"}));
                assert_eq!(h.surface("v"), None);
                assert!(!h.is_shown("v"));
                assert!(h.content("v").is_none());
                assert_eq!(h.sequence("v"), 0);
                for stale in ["action", "close", "rehost"] {
                    run(
                        &mut out,
                        &mut h,
                        json!({"type":stale,"view":"v","context":"a"}),
                    );
                }
                run(
                    &mut out,
                    &mut h,
                    render("v", t, "a", "/replacement", "again", false, ack, 8),
                );
                assert_eq!(h.sequence("v"), 0);
            }
        }
    }
}

// This test-only hasher is installed by seed.py in the test copy, never in the product.
use std::hash::{BuildHasher, DefaultHasher, Hasher};
#[derive(Default)]
pub(super) struct Seed(u64);
impl BuildHasher for Seed {
    type Hasher = DefaultHasher;
    fn build_hasher(&self) -> DefaultHasher {
        let mut h = DefaultHasher::new();
        h.write_u64(self.0);
        h
    }
}
fn seeded(seed: u64) -> Host {
    Host {
        routes: HashMap::with_hasher(Seed(seed)),
        ..Host::default()
    }
}
#[derive(Default)]
struct Ticks {
    label: Option<String>,
}
thread_local! {
    static CALLBACKS: std::cell::RefCell<Vec<String>> = const { std::cell::RefCell::new(Vec::new()) };
}
impl Extension for Ticks {
    fn poll(&self) -> Option<Duration> {
        CALLBACKS.with_borrow_mut(|q| q.push(format!("deadline:{:?}", self.label)));
        Some(Duration::from_millis(2))
    }
    fn poll_ready(&self) -> bool {
        CALLBACKS.with_borrow_mut(|q| q.push(format!("ready:{:?}", self.label)));
        self.label.as_deref() != Some("/0")
    }
    fn poll_badges_last() -> bool {
        true
    }
    fn render(&mut self, h: &mut Host, v: &str, s: Surface, a: Option<&str>) -> Result {
        self.label = h.session.clone();
        CALLBACKS.with_borrow_mut(|q| q.push(format!("render:{:?}:{v}:{s:?}:{a:?}", self.label)));
        Ok(())
    }
    fn closed(&mut self, h: &mut Host, v: &str) {
        CALLBACKS.with_borrow_mut(|q| q.push(format!("close:{v}:{}", state(h, v))));
    }
}
#[test]
fn poll_trace() {
    let mut out = std::io::BufWriter::new(
        std::fs::File::create(std::env::var("POLL_TRACE").unwrap()).unwrap(),
    );
    for seed in 0..24 {
        let mut h = seeded(seed);
        h.server = Some(Server {
            origin: "mock".into(),
            token: "".into(),
        });
        let mut inst = instances::Instances::new(Ticks::default());
        for (i, s) in ["/0", "/1", "/0", "/2"].into_iter().enumerate() {
            h.handle(&mut inst,json!({"type":"session_snapshot","context":i.to_string(),"session_dir":s,"state":{},"entries":[]})).unwrap();
        }
        for i in 0..179 {
            let j = i % 4;
            let id = format!("id:{}:ą", (i * 73) % 179);
            let surf = [
                "page", "panel", "badge", "preview", "document", "content", "popup",
            ][i % 7];
            let session = ["/0", "/1", "/0", "/2"][j];
            let mut msg = render(
                &id,
                surf,
                &j.to_string(),
                session,
                &id,
                i % 3 == 1,
                false,
                i,
            );
            h.handle(&mut inst, msg.clone()).unwrap();
            if i % 4 == 0 {
                msg["argument"] = json!(format!("new:{id}"));
                h.handle(&mut inst, msg).unwrap();
            }
            if i % 3 == 0 {
                h.handle(&mut inst, json!({"type":"close","view":id}))
                    .unwrap();
            }
            if [1, 3, 7, 16, 31, 63, 127, 178].contains(&i) {
                let mut pred = std::cell::RefCell::new(Vec::new());
                assert!(!h.has_session_view(|s, a| {
                    pred.borrow_mut().push(format!("{s:?}/{a:?}"));
                    false
                }));
                let poll = h.poll_views().cloned().collect::<Vec<_>>();
                let deadline = h.poll(&inst);
                h.render_poll_ready(&mut inst);
                let mut waits: Vec<String> =
                    poll.iter().step_by(3).map(|id| id.to_string()).collect();
                waits.push("no longer mounted".into());
                waits.sort();
                h.render_ready(&mut inst, waits.clone(), true);
                h.render_ready(&mut inst, waits, false);
                h.check_ownership();
                h.render_all(&mut inst);
                h.check_ownership();
                let calls = CALLBACKS.take();
                writeln!(
                    out,
                    "{}",
                    json!([
                        seed,
                        i,
                        poll,
                        pred.get_mut(),
                        deadline.map(|d| d.as_millis()),
                        calls
                    ])
                )
                .unwrap();
            }
        }
        for j in [0, 3, 1, 2] {
            h.handle(
                &mut inst,
                json!({"type":"context","context":j.to_string(),"session_dir":format!("/new{j}")}),
            )
            .unwrap();
            h.check_ownership();
            let calls = CALLBACKS.take();
            writeln!(out, "{}", json!([seed, j, calls])).unwrap();
        }
    }
}
