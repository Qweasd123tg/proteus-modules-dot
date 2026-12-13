// External current-thread client test only. The synthetic endpoint is restricted
// to loopback, fabricated settings and in-memory state. No model is invoked.
use crate::{conversation::Chat, events::Output, transport::Client, wire};
use proteus_contracts::{
    app_protocol::{AppExecutionState, AppRun, AppRunStatus, AppSessionSnapshot},
    domain::{AgentOutput, SessionId},
};
use serde_json::{Value, json};
use std::{sync::Arc, time::Duration};
use tokio::{
    io::{AsyncReadExt, AsyncWriteExt},
    net::{TcpListener, TcpStream},
    sync::broadcast,
    time::timeout,
};
use wire::config::{ConfigModel, ConfigSummary, ModelOption};
use wire::{AppServerEvent, StdioOutput};

const A: &str = "provider-A";
const B: &str = "provider-B";
const MODEL: &str = "shared/name";
const OTHER: &str = "other";
const DIR: &str = "synth";
const SETTING: &str = "POST /session/setting?catalog=local HTTP/1.1";
const GET: &str = "GET /config?session_dir=synth HTTP/1.1";
const SEND: &str = "POST /send-async HTTP/1.1";
const WAIT: Duration = Duration::from_secs(4);
const HIGH: &str = "high";
const LOW: &str = "low";
const DEFAULT: &str = "default";

fn selection(provider: &str, effort: &str) -> Value {
    json!({"id":MODEL,"providerID":provider,"variant":effort})
}

#[derive(Clone, Copy, Debug, PartialEq)]
enum Control {
    Normal,
    Missing,
    NoHigh,
    EmptyStringDefault,
    Unsupported,
}
fn config(p: &str, level: &str, control: Control) -> ConfigSummary {
    let mut cfg = ConfigSummary {
        module_epoch: if p == A { 1 } else { 2 },
        model: Some(ConfigModel {
            provider: p.into(),
            name: MODEL.into(),
            label: format!("{p}/{MODEL}"),
        }),
        model_options: [(A, MODEL), (B, MODEL), (A, OTHER)]
            .iter()
            .map(|&(x, y)| ModelOption {
                provider: x.into(),
                name: y.into(),
                label: format!("{x}/{y}"),
                reasoning_efforts: vec![LOW.into(), HIGH.into()],
                ..Default::default()
            })
            .collect(),
        session_dir: Some(DIR.into()),
        ..Default::default()
    };
    cfg.reasoning.enabled = true;
    cfg.reasoning.effort = (level != DEFAULT).then(|| level.into());
    cfg.reasoning.effort_options = vec![LOW.into(), HIGH.into()];
    if control != Control::Missing {
        let default = if control == Control::EmptyStringDefault {
            "effort:"
        } else {
            "_default"
        };
        let current = if level == DEFAULT {
            default.into()
        } else {
            format!("effort:{level}")
        };
        let mut opts = vec![default, "effort:low"];
        if control != Control::NoHigh {
            opts.push("effort:high")
        }
        let ctl = if control == Control::Unsupported {
            json!({"type":"future","value":current})
        } else {
            json!({"type":"select","value":current,
                "options":opts.into_iter().map(|value|json!({"name":value,"value":value,"description":null})).collect::<Vec<_>>()})
        };
        cfg.session_settings.push(
            serde_json::from_value(json!({
                "id":"reasoning_effort","name":"Reasoning","category":"thought_level","control":ctl
            }))
            .unwrap(),
        );
    }
    cfg
}
fn wire_config(config: &ConfigSummary) -> Value {
    let v = json!(config);
    let cached: proteus_contracts::app_protocol::config::ConfigSummary =
        serde_json::from_value(v.clone()).unwrap();
    assert_eq!(v, json!(cached));
    v
}
fn ack(id: Option<String>, output: Option<Value>, error: Option<&str>) -> Value {
    let v = json!(StdioOutput::Response {
        id,
        ok: error.is_none(),
        output,
        error: error.map(String::from)
    });
    let cached: proteus_contracts::app_protocol::StdioOutput =
        serde_json::from_value(v.clone()).unwrap();
    assert_eq!(v, json!(cached));
    v
}
fn event(e: AppServerEvent) -> Vec<u8> {
    let mut buf = b"event: output\ndata: ".to_vec();
    serde_json::to_writer(&mut buf, &StdioOutput::Event { event: Box::new(e) }).unwrap();
    buf.extend_from_slice(b"\n\n");
    buf
}
async fn chunk(stream: &mut TcpStream, data: &[u8]) {
    let mut body = format!("{:x}\r\n", data.len()).into_bytes();
    body.extend_from_slice(data);
    body.extend_from_slice(b"\r\n");
    stream.write_all(&body).await.unwrap()
}
async fn request(listener: &TcpListener) -> (TcpStream, String, Vec<u8>) {
    let (mut stream, peer) = listener.accept().await.unwrap();
    assert!(peer.ip().is_loopback());
    let mut read = vec![];
    let mut data = [0; 2048];
    loop {
        let n = stream.read(&mut data).await.unwrap();
        assert!(n > 0 && read.len() < 65536);
        read.extend_from_slice(&data[..n]);
        let Some(at) = read.windows(4).position(|w| w == b"\r\n\r\n") else {
            continue;
        };
        let lines = std::str::from_utf8(&read[..at]).unwrap();
        let size: usize = lines
            .lines()
            .filter_map(|s| s.split_once(':'))
            .find_map(|(k, v)| {
                k.eq_ignore_ascii_case("content-length")
                    .then(|| v.trim().parse().unwrap())
            })
            .unwrap_or(0);
        if read.len() == at + 4 + size {
            return (
                stream,
                lines.lines().next().unwrap().to_owned(),
                read[at + 4..].to_vec(),
            );
        }
    }
}
async fn reply(mut stream: TcpStream, value: Value) {
    let body = value.to_string();
    stream.write_all(format!("HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{body}",body.len()).as_bytes()).await.unwrap();
    stream.shutdown().await.unwrap()
}
fn drained(rx: &mut broadcast::Receiver<bytes::Bytes>) -> Vec<Value> {
    let mut values = vec![];
    loop {
        match rx.try_recv() {
            Ok(frame) => {
                values.push(serde_json::from_slice(frame.strip_prefix(b"data: ").unwrap()).unwrap())
            }
            Err(broadcast::error::TryRecvError::Empty) => break,
            Err(e) => panic!("{e:?}"),
        }
    }
    values
}
#[derive(Clone, Copy, Debug, PartialEq)]
enum Answer {
    Ok,
    RefuseModel,
    RefuseEffort,
    DropFirst,
    DropSecond,
    DropAfterCommit,
    BadAck,
    MetadataOnly,
    SameOnSuccess,
}
#[derive(Clone, Copy)]
struct Case {
    name: &'static str,
    requested: &'static str,
    model: &'static str,
    variant: Option<&'static str>,
    initial: &'static str,
    b_effort: &'static str,
    control: Control,
    response: Answer,
    reload: bool,
    expected: &'static str,
    err: Option<&'static str>,
    prompt: bool,
}
const BASE: Case = Case {
    name: "success",
    requested: B,
    model: MODEL,
    variant: Some(HIGH),
    initial: LOW,
    b_effort: LOW,
    control: Control::Normal,
    response: Answer::Ok,
    reload: true,
    expected: "GME",
    err: None,
    prompt: false,
};
const REFUSED: Case = Case {
    name: "partial",
    response: Answer::RefuseEffort,
    err: Some("fixture: rejected effort"),
    prompt: true,
    ..BASE
};
const INVALID: &str = "Уровень рассуждений не поддерживается моделью";
const MISSING: &str = "У модели нет настройки уровня рассуждений";
fn cases() -> Vec<Case> {
    vec![
        Case {
            name: "same",
            requested: A,
            variant: Some(LOW),
            expected: "",
            ..BASE
        },
        Case {
            name: "same-implicit-default",
            requested: A,
            variant: None,
            initial: DEFAULT,
            expected: "",
            ..BASE
        },
        Case {
            name: "same-invalid",
            requested: A,
            variant: Some("impossible"),
            expected: "",
            err: Some(INVALID),
            ..BASE
        },
        Case {
            name: "different-invalid",
            variant: Some("impossible"),
            expected: "G",
            err: Some(INVALID),
            ..BASE
        },
        Case {
            name: "not-offered",
            requested: "missing",
            expected: "G",
            err: Some("Модель недоступна в этом профиле"),
            ..BASE
        },
        Case {
            name: "model-rejected",
            response: Answer::RefuseModel,
            expected: "GM",
            err: Some("fixture: rejected model"),
            ..BASE
        },
        Case {
            name: "effort-only-rejected",
            requested: A,
            expected: "E",
            ..REFUSED
        },
        REFUSED,
        Case {
            name: "partial-no-epoch",
            reload: false,
            ..REFUSED
        },
        Case {
            name: "legacy-default-rejected",
            variant: None,
            ..REFUSED
        },
        Case {
            name: "missing-control",
            control: Control::Missing,
            expected: "GM",
            err: Some(MISSING),
            prompt: true,
            ..BASE
        },
        Case {
            name: "unsupported-control",
            control: Control::Unsupported,
            expected: "GM",
            err: Some(MISSING),
            ..BASE
        },
        Case {
            name: "effort-options-shrank",
            control: Control::NoHigh,
            expected: "GM",
            err: Some("Уровень недоступен"),
            prompt: true,
            ..BASE
        },
        Case {
            name: "missing-default-control",
            control: Control::Missing,
            variant: None,
            expected: "GM",
            prompt: true,
            ..BASE
        },
        Case {
            name: "implicit-default",
            variant: None,
            prompt: true,
            ..BASE
        },
        Case {
            name: "explicit-default",
            variant: Some(DEFAULT),
            ..BASE
        },
        Case {
            name: "empty-default-control",
            control: Control::EmptyStringDefault,
            variant: None,
            ..BASE
        },
        Case {
            name: "already-high",
            b_effort: HIGH,
            expected: "GM",
            ..BASE
        },
        Case {
            name: "effort-only",
            requested: A,
            expected: "E",
            ..BASE
        },
        Case {
            prompt: true,
            ..BASE
        },
        Case {
            name: "same-provider-partial",
            requested: A,
            model: OTHER,
            reload: false,
            ..REFUSED
        },
        Case {
            name: "same-provider-ok",
            requested: A,
            model: OTHER,
            reload: false,
            prompt: true,
            ..BASE
        },
        Case {
            name: "lost-first",
            response: Answer::DropFirst,
            expected: "GM",
            err: Some("<transport>"),
            prompt: true,
            ..BASE
        },
        Case {
            name: "lost-second",
            response: Answer::DropSecond,
            err: Some("<transport>"),
            prompt: true,
            ..BASE
        },
        Case {
            name: "lost-second-committed",
            response: Answer::DropAfterCommit,
            err: Some("<transport>"),
            prompt: true,
            ..BASE
        },
        Case {
            name: "invalid-second-ack",
            response: Answer::BadAck,
            err: Some("<decode>"),
            prompt: true,
            ..BASE
        },
        Case {
            name: "same-label-metadata-only",
            response: Answer::MetadataOnly,
            expected: "GM",
            err: Some(MISSING),
            prompt: true,
            reload: false,
            ..BASE
        },
        Case {
            name: "same-label-success",
            response: Answer::SameOnSuccess,
            requested: A,
            expected: "E",
            prompt: true,
            reload: false,
            ..BASE
        },
        Case {
            name: "unsupported-control-then-prompt",
            control: Control::Unsupported,
            expected: "GM",
            err: Some(MISSING),
            prompt: true,
            ..BASE
        },
        Case {
            name: "default-with-no-control-already-default",
            control: Control::Missing,
            b_effort: DEFAULT,
            variant: None,
            expected: "GM",
            prompt: true,
            ..BASE
        },
    ]
}
async fn observe(case: Case, fixed: bool) {
    let listener = TcpListener::bind(("127.0.0.1", 0)).await.unwrap();
    let addr = listener.local_addr().unwrap();
    assert!(addr.ip().is_loopback());
    let (tx, mut events) = broadcast::channel(100);
    let chat = Arc::new(Chat::new(
        Client::new(addr, "inert-test-only".into()),
        DIR.into(),
        Output {
            id: "ses_synth".into(),
            children: Default::default(),
            location: json!({}),
            tx,
            sequence: Default::default(),
        },
        "synthetic",
        &Arc::default(),
        None,
        true,
    ));
    let mut host = config(A, case.initial, Control::Normal);
    let begin = chat.clone();
    let ready = tokio::spawn(async move { begin.ready().await });
    let (stream, path, body) = request(&listener).await;
    assert_eq!(path, "GET /config/local?session_dir=synth HTTP/1.1");
    assert!(body.is_empty());
    reply(stream, wire_config(&host)).await;
    let (mut sse, path, body) = request(&listener).await;
    assert_eq!(path, "GET /events?session_dir=synth HTTP/1.1");
    assert!(body.is_empty());
    sse.write_all(b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\nContent-Type: text/event-stream\r\nConnection: close\r\n\r\n").await.unwrap();
    let snapshot = AppSessionSnapshot {
        session_id: SessionId::from_u128(57),
        stream_id: "stream-57".into(),
        seq: 0,
        root_thread_id: None,
        history: None,
        transcript: vec![],
        execution: AppExecutionState {
            active: None,
            last: None,
        },
    };
    chunk(
        &mut sse,
        &event(AppServerEvent::SessionSnapshot {
            snapshot: Box::new(snapshot),
        }),
    )
    .await;
    ready.await.unwrap().unwrap();
    assert!(drained(&mut events).is_empty());
    let prior = selection(A, case.initial);
    assert_eq!(chat.info().await["model"], prior);
    let initial_summary = chat.state.lock().await.config.clone();
    let initial_wire = wire_config(&host);
    assert_eq!(json!(&*initial_summary), initial_wire);
    let mut confirmed = initial_wire.clone();
    let mut n_acks = 0;
    let mut target = json!({"providerID":case.requested,"id":case.model});
    if let Some(v) = case.variant {
        target["variant"] = json!(v);
    }
    let api = chat.route("POST", &["model"], "", json!({"model":target}));
    tokio::pin!(api);
    let mut calls = String::new();
    let mut issued = vec![];
    let mut epoch = false;
    let result = loop {
        tokio::select! {
            result=&mut api=>break result,
            (stream,path,data)=request(&listener)=>{
                if path==GET{
                    calls.push('G');assert!(data.is_empty());
                    reply(stream,wire_config(&host)).await;
                }else{
                    assert_eq!(path,SETTING);
                    let update:wire::http::SetSessionSettingRequest=serde_json::from_slice(&data).unwrap();
                    assert_eq!(json!(update),serde_json::from_slice::<Value>(&data).unwrap());
                    assert_eq!(update.session_dir,std::path::Path::new(DIR));assert_eq!(update.id,None);
                    issued.push(json!(update.setting));
                    let reject=match update.setting.id.as_str(){
                        "model"=>{
                            calls.push('M');
                            assert_eq!(update.setting.value,json!({"provider":case.requested,"model":case.model}));
                            if case.response==Answer::DropFirst {drop(stream);continue;}
                            if case.response==Answer::RefuseModel {Some("fixture: rejected model")}else{
                                if case.response==Answer::MetadataOnly {
                                    host=config(A,case.initial,Control::Missing);
                                }else{
                                    host=config(case.requested,case.b_effort,case.control);
                                    let active=host.model.as_mut().unwrap();
                                    active.name=case.model.into();
                                    active.label=format!("{}/{}",case.requested,case.model);
                                }
                                host.display_text="accepted first summary".into();
                                host.tools_enabled=vec!["marker-one".into()];
                                if case.reload{
                                    epoch=true;
                                    chunk(&mut sse,&event(AppServerEvent::ModulesReloaded{old_epoch:1,new_epoch:2,tool_names:vec![]})).await;
                                }
                                None
                            }
                        }
                        "reasoning_effort"=>{
                            calls.push('E');
                            let level=case.variant.unwrap_or(DEFAULT);
                            let expected=match (level,case.control){
                                (DEFAULT,Control::EmptyStringDefault)=>"effort:".to_owned(),
                                (DEFAULT,_)=>"_default".to_owned(),
                                _=>format!("effort:{level}")
                            };
                            assert_eq!(update.setting.value,expected);
                            if case.response==Answer::DropSecond{drop(stream);continue;}
                            if case.response==Answer::RefuseEffort{Some("fixture: rejected effort")}else{
                                if case.response!=Answer::SameOnSuccess{
                                    host=config(case.requested,level,case.control);
                                    let active=host.model.as_mut().unwrap();
                                    active.name=case.model.into();
                                    active.label=format!("{}/{}",case.requested,case.model);
                                }
                                host.display_text="accepted effort summary".into();
                                host.tools_enabled=vec!["marker-two".into()];
                                if case.response==Answer::DropAfterCommit{drop(stream);continue;}
                                if case.response==Answer::BadAck{
                                    reply(stream,ack(None,Some(json!({"catalog_pending":false})),None)).await;
                                    continue;
                                }
                                None
                            }
                        }
                        unexpected=>panic!("unexpected update: {unexpected}")
                    };
                    if reject.is_none() {
                        confirmed=wire_config(&host); n_acks+=1;
                    }
                    let config=reject.is_none().then(||json!({"config":wire_config(&host),"catalog_pending":false}));
                    reply(stream,ack(None,config,reject)).await;
                }
                assert!(case.expected.starts_with(&calls),"{}: extra {calls}",case.name);
            }
        }
    };
    assert_eq!(calls, case.expected);
    let err = match result {
        Ok(v) => {
            assert_eq!(v, Some(Value::Null));
            None
        }
        Err(e) => Some(format!("{e:#}")),
    };
    match case.err {
        Some("<transport>") => assert!(err.as_ref().is_some_and(|v| !v.is_empty())),
        Some("<decode>") => assert!(err.as_ref().is_some_and(|v| v.contains("ConfigSummary"))),
        _ => assert_eq!(err.as_deref(), case.err, "{}", case.name),
    }
    let host_wire = wire_config(&host);
    let model_of = |cfg: &Value| json!({"providerID":cfg["model"]["provider"],"id":cfg["model"]["name"],"variant":cfg["reasoning"]["effort"].as_str().unwrap_or(DEFAULT)});
    let host_model = model_of(&host_wire);
    let actual = chat.state.lock().await.config.clone();
    let unchanged_address = Arc::ptr_eq(&initial_summary, &actual);
    let expected_cfg = if fixed || err.is_none() {
        &confirmed
    } else {
        &initial_wire
    };
    assert_eq!(
        json!(&*actual),
        *expected_cfg,
        "entire config mismatch on {}",
        case.name
    );
    if fixed {
        assert_eq!(unchanged_address, n_acks == 0);
    }
    let shown = chat.info().await["model"].clone();
    let expected = model_of(expected_cfg);
    assert_eq!(shown, expected);
    let notifications = drained(&mut events);
    if shown == prior {
        assert!(notifications.is_empty());
    } else {
        assert_eq!(notifications.len(), 1);
        assert_eq!(notifications[0]["type"], "session.model.selected");
        assert_eq!(
            notifications[0]["data"],
            json!({"model":shown,"previous":prior,"sessionID":"ses_synth"})
        );
    }
    let mut follow = Value::Null;
    if case.prompt {
        // Native UI posts the currently displayed model before a prompt. Test
        // that exact operation, separately from the initial selection above.
        let again = chat.route("POST", &["model"], "", json!({"model":shown}));
        tokio::pin!(again);
        tokio::select! {
            result=&mut again=>assert_eq!(result.unwrap(),Some(Value::Null)),
            (_,path,_)=request(&listener)=>panic!("preprompt re-selection issued {path}")
        }
        assert!(drained(&mut events).is_empty());
        let msg = "next synthetic prompt";
        let send = chat.route("POST", &["prompt"], "", json!({"id":"msg_next","text":msg}));
        tokio::pin!(send);
        let (stream, path, body) = tokio::select! {
            x=request(&listener)=>x,
            v=&mut send=>panic!("prompt unexpectedly ended {v:?}")
        };
        assert_eq!(path, SEND);
        let req: wire::http::SendRequest = serde_json::from_slice(&body).unwrap();
        let input: Value = serde_json::from_slice(&body).unwrap();
        assert_eq!(input, json!(req));
        assert_eq!(req.session_dir, std::path::Path::new(DIR));
        assert_eq!(req.text, msg);
        assert!(req.images.is_empty());
        assert_eq!(
            input["options"],
            json!(proteus_contracts::domain::RunOptions::default())
        );
        assert!(
            input.get("model").is_none()
                && input.get("provider").is_none()
                && input.get("variant").is_none()
        );
        let run = req.id.unwrap();
        assert!(run.starts_with("run_"));
        reply(
            stream,
            ack(
                Some(run.clone()),
                Some(json!({"accepted":true,"queued":false,"run_id":run})),
                None,
            ),
        )
        .await;
        assert_eq!(send.await.unwrap().unwrap()["data"]["id"], "msg_next");
        assert!(chat.running().await);
        let finished = AppRun {
            run_id: run,
            status: AppRunStatus::Success,
            options: Default::default(),
            error: None,
        };
        let batch = [
            event(AppServerEvent::UserMessageSubmitted {
                text: msg.into(),
                images: vec![],
            }),
            event(AppServerEvent::TurnOutput {
                output: Box::new(AgentOutput::text("synthetic answer")),
            }),
            event(AppServerEvent::ExecutionUpdated {
                execution: AppExecutionState {
                    active: None,
                    last: Some(finished),
                },
            }),
        ]
        .concat();
        chunk(&mut sse, &batch).await;
        let mut types = Vec::new();
        let mut steps = vec![];
        loop {
            let frame = events.recv().await.unwrap();
            let e: Value = serde_json::from_slice(frame.strip_prefix(b"data: ").unwrap()).unwrap();
            let kind = e["type"].as_str().unwrap();
            assert_ne!(kind, "session.model.selected");
            if kind == "session.step.started" {
                steps.push(e["data"]["model"].clone())
            }
            types.push(kind.to_owned());
            if kind == "session.execution.succeeded" {
                break;
            }
        }
        assert_eq!(steps, vec![shown.clone()]);
        assert_eq!(chat.info().await["model"], shown);
        assert!(!chat.running().await);
        assert_eq!(
            types,
            [
                "session.inbox.enqueued",
                "session.execution.started",
                "session.inbox.delivered",
                "session.renamed",
                "session.step.started",
                "session.step.first-token",
                "session.text.started",
                "session.text.ended",
                "session.step.streamed",
                "session.step.ended",
                "session.execution.succeeded"
            ]
        );
        follow = json!({"reselect_calls":0,"send_route":path,"body_keys":input.as_object().unwrap().keys().collect::<Vec<_>>(),"options":input["options"],"host_at_send":host_model,"step_label":steps[0],"notices":types});
    }
    assert!(drained(&mut events).is_empty());
    println!(
        "ACK {}",
        json!({"case":case.name,"ack_count":n_acks,"last_confirmed":model_of(&confirmed),"same_arc":unchanged_address,"initial":initial_wire["display_text"],"ack":confirmed["display_text"],"host":host_wire["display_text"],"client":actual.display_text,"tools":actual.tools_enabled,"epoch":actual.module_epoch,"session_controls":actual.session_settings})
    );
    println!(
        "OBS {}",
        json!({"case":case.name,"initial":prior,"requested":target,"calls":calls,"writes":issued,"reload_sent":epoch,"error":err,"host":host_model,"client":shown,"selected":notifications.len(),"follow":follow})
    );
}
#[tokio::test(flavor = "current_thread")]
async fn characterize() {
    let fixed = match std::env::var("SIDE").unwrap().as_str() {
        "before" => false,
        "after" => true,
        x => panic!("bad side {x}"),
    };
    for case in cases() {
        timeout(WAIT, observe(case, fixed))
            .await
            .unwrap_or_else(|_| panic!("timeout {}", case.name));
    }
}
