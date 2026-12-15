// Append to crates/proteus-module-protocol/tests/broker_v1.rs in a disposable copy.
#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn reply_delivery_matrix() -> Result<()> {
    use proteus_module_protocol::v1::NoAsyncHostRequests;
    let target = export("workflow", "fixture.workflow");
    let child = export("context", "fixture.context");
    let max_wait = Duration::from_secs(10);
    let b = broker(ComponentBrokerOptions {
        max_active_roots: 1,
        max_pending_roots: 2,
        cancel_grace: Duration::from_secs(3),
        ..ComponentBrokerOptions::default()
    })?;
    let pid = b.snapshot()?.pid;
    ensure!(pid.is_some());

    for i in 0..24 {
        let echo = json!({"op":"echo", "value": ["пример",i]});
        let expected = json!(["пример", i]);
        ensure!(
            value(b.invoke_bootstrap(&target, PROCESS_WORKFLOW_METHOD, echo.clone(), max_wait,)?)?
                == expected
        );
        let a = b
            .start_invocation(&target, "bad.method", json!({}), max_wait)
            .await
            .unwrap_err();
        let c = b
            .invoke_blocking(&target, "bad.method", json!({}), max_wait)
            .unwrap_err();
        ensure!(a == c && a.kind == ComponentBrokerErrorKind::InvalidInput);
        println!("ROW|boot|{i}|{expected}|{c:?}");
    }

    for i in 0..96usize {
        let sync = i & 1 == 0;
        let sync_cancel = i & 2 == 0;
        let queue_first = i & 4 == 0;
        let cause = [
            CancelCause::User,
            CancelCause::Shutdown,
            CancelCause::Timeout,
        ][(i / 8) % 3];
        let expect_cancel = if cause == CancelCause::Timeout {
            InvocationTerminal::TimedOut
        } else {
            InvocationTerminal::Canceled
        };
        let echo = json!({"op":"echo","value": [i,"λ"]});
        let expected = json!([i, "λ"]);
        let wait = json!({"op":"wait_cancel"});
        let mut root = b
            .start_invocation(&target, PROCESS_WORKFLOW_METHOD, wait, max_wait)
            .await?;
        ensure!(Some(root.pid()) == pid);
        let parent = root.invocation().clone();
        let mut queued = b
            .start_invocation(&target, PROCESS_WORKFLOW_METHOD, echo.clone(), max_wait)
            .await?;
        let overflow_async = b
            .start_invocation(&target, PROCESS_WORKFLOW_METHOD, echo.clone(), max_wait)
            .await
            .unwrap_err();
        let overflow_blocking = b
            .invoke_blocking(&target, PROCESS_WORKFLOW_METHOD, echo.clone(), max_wait)
            .unwrap_err();
        ensure!(
            overflow_async == overflow_blocking
                && overflow_async.kind == ComponentBrokerErrorKind::Admission
        );
        let nested = if sync {
            b.invoke_nested_blocking(
                &parent,
                &child,
                PROCESS_CONTEXT_BUILD_METHOD,
                echo.clone(),
                max_wait,
            )?
        } else {
            let mut n = b
                .start_nested_invocation(
                    &parent,
                    &child,
                    PROCESS_CONTEXT_BUILD_METHOD,
                    echo.clone(),
                    max_wait,
                    Arc::new(NoAsyncHostRequests),
                )
                .await?;
            ensure!(
                n.invocation().root_id() == parent.id()
                    && n.invocation().parent_id() == Some(parent.id())
                    && n.invocation().depth() == 1
                    && Some(n.pid()) == pid
            );
            n.result().await?
        };
        ensure!(value(nested)? == expected);
        let closed = b
            .invoke_bootstrap(&target, PROCESS_WORKFLOW_METHOD, echo.clone(), max_wait)
            .unwrap_err();
        ensure!(closed.kind == ComponentBrokerErrorKind::BootstrapClosed);
        if queue_first {
            if sync_cancel {
                queued.cancel(cause)?;
            } else {
                queued.cancel_handle().cancel_async(cause).await?;
            }
        }
        if sync_cancel {
            root.cancel(cause)?;
        } else {
            root.cancel_handle().cancel_async(cause).await?;
        }
        let terminal = root.result().await?;
        ensure!(terminal == expect_cancel);
        let again = root.result().await.unwrap_err();
        ensure!(again.kind == ComponentBrokerErrorKind::InvalidInput);
        let mut q = queued.result().await?;
        if queue_first {
            ensure!(q == expect_cancel);
        } else {
            ensure!(value(q.clone())? == expected);
            if let InvocationTerminal::Success(data) = &mut q {
                ensure!(data["pid"] == json!(pid));
                data.as_object_mut().unwrap().remove("pid");
            }
        }
        let stale = root.cancel(cause).unwrap_err();
        ensure!(stale.kind == ComponentBrokerErrorKind::ParentInactive);
        ensure!(root.cancel_handle().cancel_async(cause).await.unwrap_err() == stale);
        let stale_parent = b
            .invoke_nested_blocking(
                &parent,
                &child,
                PROCESS_CONTEXT_BUILD_METHOD,
                echo.clone(),
                max_wait,
            )
            .unwrap_err();
        ensure!(stale_parent.kind == ComponentBrokerErrorKind::ParentInactive);
        ensure!(
            b.start_nested_invocation(
                &parent,
                &child,
                PROCESS_CONTEXT_BUILD_METHOD,
                echo.clone(),
                max_wait,
                Arc::new(NoAsyncHostRequests)
            )
            .await
            .unwrap_err()
                == stale_parent
        );
        let follow = if sync {
            b.invoke_blocking(&target, PROCESS_WORKFLOW_METHOD, echo, max_wait)?
        } else {
            b.invoke(&target, PROCESS_WORKFLOW_METHOD, echo, max_wait)
                .await?
        };
        ensure!(value(follow)? == expected);
        let snapshot = b.snapshot()?;
        ensure!(
            snapshot.pid == pid
                && snapshot.active_invocations == 0
                && snapshot.pending_invocations == 0
                && snapshot.pending_callbacks == 0
                && snapshot.last_failure.is_none()
        );
        println!(
            "ROW|mixed|{i}|{sync}|{sync_cancel}|{queue_first}|{cause:?}|{expected}|{terminal:?}|{q:?}|{overflow_async:?}|{closed:?}|{again:?}|{stale:?}|{stale_parent:?}"
        );
    }
    Ok(())
}
