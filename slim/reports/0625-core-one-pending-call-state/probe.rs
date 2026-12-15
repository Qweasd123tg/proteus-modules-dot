// Append to crates/proteus-module-protocol/src/v1/runtime_tests.rs in a disposable tree.
enum Reply139 {
    Sync(mpsc::Receiver<InvocationTerminal>),
    Async(oneshot::Receiver<InvocationTerminal>),
    Gone,
}
impl Reply139 {
    fn read(self, pid: u32) -> Result<String> {
        let reply = match self {
            Self::Sync(rx) => {
                let value = rx.try_recv()?;
                ensure!(matches!(
                    rx.try_recv(),
                    Err(mpsc::TryRecvError::Disconnected)
                ));
                value
            }
            Self::Async(mut rx) => {
                let value = rx.try_recv()?;
                ensure!(matches!(
                    rx.try_recv(),
                    Err(oneshot::error::TryRecvError::Closed)
                ));
                value
            }
            Self::Gone => return Ok("gone".into()),
        };
        if let InvocationTerminal::Success(value) = reply {
            ensure!(value["pid"] == pid);
            return Ok(value["value"].to_string());
        }
        Ok(format!("{reply:?}"))
    }
}
fn register139(
    state: &mut LoopState,
    data: Value,
    parent: Option<InvocationRef>,
    asynchronous: bool,
) -> Result<(InvocationRef, Reply139)> {
    let (mut req, ack, sync) = request(state, data, parent);
    let reply = if asynchronous {
        let (sender, rx) = oneshot::channel();
        req.terminal = TerminalSender::Async(sender);
        Reply139::Async(rx)
    } else {
        Reply139::Sync(sync)
    };
    state.accept_start(req);
    Ok((ack.recv_timeout(WAIT)??.invocation, reply))
}
fn stop139(
    state: &mut LoopState,
    handle: &InvocationRef,
    reply: &mut Reply139,
    mode: &str,
) -> Result<()> {
    match mode {
        "due" => {
            state
                .pending
                .get_mut(handle.id())
                .unwrap()
                .invocation
                .deadline = Instant::now();
            state.enforce_deadlines();
        }
        "gone" => {
            assert!(matches!(reply, Reply139::Async(_)));
            *reply = Reply139::Gone;
            state.enforce_deadlines();
        }
        "user" => state.cancel(handle.id(), handle.generation(), CancelCause::User)?,
        "limit" => state.cancel(handle.id(), handle.generation(), CancelCause::Timeout)?,
        "exit" => state.cancel(handle.id(), handle.generation(), CancelCause::Shutdown)?,
        "keep" => {}
        _ => unreachable!(),
    }
    Ok(())
}
fn started139(state: &mut LoopState, inv: &InvocationRef) -> Result<()> {
    let frame = receive(state)?;
    ensure!(frame["method"] == "module.progress" && frame["params"]["invocation_id"] == inv.id());
    state.handle_frame(frame);
    ensure!(state.pending[inv.id()].is_visible_to_worker());
    Ok(())
}
fn settle139(mode: &str) -> &'static str {
    match mode {
        "limit" | "due" => "TimedOut",
        "gone" => "gone",
        "exit" | "user" => "Canceled",
        _ => unreachable!(),
    }
}
#[test]
fn arch139_matrix() -> Result<()> {
    println!(
        "\nLAYOUT|{}",
        std::mem::size_of::<crate::v1::pending::PendingInvocation>()
    );
    let mut s = state(fixture())?;
    s.options.cancel_grace = Duration::from_secs(5);
    let delay = json!({"op":"wait_cancel","notify_started":true});
    let mut row = 0;
    for asynchronous in [false, true] {
        for reset in [false, true] {
            for a in ["user", "limit", "exit", "due", "gone"] {
                for q in ["user", "limit", "exit", "due", "gone", "keep"] {
                    let (active, mut ar) =
                        register139(&mut s, delay.clone(), None, asynchronous || a == "gone")?;
                    started139(&mut s, &active)?;
                    let pid = s.worker.as_ref().unwrap().pid;
                    let payload = json!([row,"Сессия 🦀",null, {"wait":true}]);
                    let (queued, mut qr) = register139(
                        &mut s,
                        json!({"op":"echo","value":payload}),
                        None,
                        asynchronous || q == "gone",
                    )?;
                    let (child, cr) =
                        register139(&mut s, delay.clone(), Some(queued.clone()), !asynchronous)?;
                    started139(&mut s, &child)?;
                    let (_, fr) = register139(
                        &mut s,
                        json!({"op":"echo","value":"next"}),
                        None,
                        asynchronous,
                    )?;
                    ensure!(
                        s.active_roots == 1
                            && s.active_nested == 1
                            && s.pending.len() == 4
                            && s.queued_roots.len() == 2
                    );
                    ensure!(!s.pending[queued.id()].is_visible_to_worker());
                    stop139(&mut s, &queued, &mut qr, q)?;
                    if q == "keep" {
                        s.cancel(child.id(), child.generation(), CancelCause::User)?;
                    }
                    stop139(&mut s, &active, &mut ar, a)?;
                    // Second cancellation must not change an earlier disposition.
                    s.cancel(
                        active.id(),
                        active.generation(),
                        if matches!(a, "limit" | "due") {
                            CancelCause::User
                        } else {
                            CancelCause::Timeout
                        },
                    )?;
                    let queued_count = 1 + usize::from(q == "keep");
                    ensure!(
                        s.queued_roots.len() == queued_count && s.pending.len() == queued_count + 2
                    );
                    ensure!(s.active_roots == 1 && s.active_nested == 1);
                    let generation = s.generation;
                    if reset {
                        s.reset_generation(ComponentFailure::Shutdown);
                        ensure!(s.generation == generation + 1 && s.worker.is_none());
                    } else {
                        for _ in 0..2 + queued_count {
                            let frame = receive(&mut s)?;
                            s.handle_frame(frame);
                        }
                        ensure!(
                            s.worker.as_ref().unwrap().pid == pid && s.generation == generation
                        );
                    }
                    assert_clean(&s)?;
                    let result = [ar.read(pid)?, qr.read(pid)?, cr.read(pid)?, fr.read(pid)?];
                    let lost = "ComponentLost(Shutdown)";
                    let expected_q = if q != "keep" {
                        settle139(q).to_string()
                    } else if reset {
                        lost.to_string()
                    } else {
                        payload.to_string()
                    };
                    let expected_child = if matches!(q, "limit" | "due") {
                        "TimedOut"
                    } else {
                        "Canceled"
                    };
                    let expected_f = if reset { lost } else { r#""next""# };
                    assert_eq!(
                        result,
                        [settle139(a), &expected_q, expected_child, expected_f]
                    );
                    println!(
                        "ROW|{row}|{asynchronous}|{reset}|{a}|{q}|{queued_count}|{}",
                        result.join("|")
                    );
                    row += 1;
                }
            }
        }
    }
    assert_eq!(row, 120);
    s.options.cancel_grace = Duration::from_nanos(1);
    for asynchronous in [false, true] {
        for cause in [
            CancelCause::User,
            CancelCause::Shutdown,
            CancelCause::Timeout,
        ] {
            let (active, ar) = register139(&mut s, delay.clone(), None, asynchronous)?;
            started139(&mut s, &active)?;
            let (_, fr) = register139(
                &mut s,
                json!({"op":"echo","value":"next"}),
                None,
                !asynchronous,
            )?;
            let pid = s.worker.as_ref().unwrap().pid;
            let generation = s.generation;
            s.cancel(active.id(), generation, cause)?;
            let previous = Instant::now();
            while Instant::now() == previous {
                std::hint::spin_loop()
            }
            s.enforce_deadlines();
            ensure!(
                s.generation == generation + 1
                    && s.last_failure == Some(ComponentFailure::CancelGrace)
            );
            assert_clean(&s)?;
            let active = ar.read(pid)?;
            let follower = fr.read(pid)?;
            assert_eq!(active, format!("{:?}", InvocationTerminal::canceled(cause)));
            assert_eq!(follower, "ComponentLost(CancelGrace)");
            println!("ROW|{row}|{asynchronous}|grace|{cause:?}|{active}|{follower}");
            row += 1;
        }
    }
    Ok(())
}
