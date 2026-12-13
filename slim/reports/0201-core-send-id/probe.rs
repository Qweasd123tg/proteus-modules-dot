// Appended to the scratch copy only, so the test sees private context and receipts.
#[cfg(test)]
mod fixture {
    use super::*;
    use crate::contracts::{
        AgentProfile, ApprovalResponse, CancellationToken, EventSink, UserInputRequest,
    };
    use crate::domain::{new_session_id, new_thread_id, new_turn_id};
    use crate::process::{Config, Role, RunnerInner, Script, Step, message, pool::PooledChild};
    use async_trait::async_trait;
    use proteus_contracts::app_protocol::AppSubagentSession;

    struct AtFirstBinding(Option<Arc<ChildMailbox>>);
    #[async_trait]
    impl EventSink for AtFirstBinding {
        async fn append(&self, event: EventEnvelope) -> Result<()> {
            assert!(matches!(event.event, Event::SubagentSessionBound { .. }));
            // The primary A response is already inside handle_output, and
            // drive_turn has not yet observed its terminal verdict.
            if let Some(queue) = &self.0 {
                assert_eq!(queue.enqueue(message("B"))?, 1);
                assert_eq!(queue.enqueue(message("C"))?, 2);
            }
            Ok(())
        }
    }
    struct NoInteraction;
    #[async_trait]
    impl ApprovalTransport for NoInteraction {
        fn can_request_approval(&self) -> bool {
            false
        }
        async fn request_approval(&self, _: ApprovalRequest) -> Result<ApprovalResponse> {
            unreachable!()
        }
    }
    #[async_trait]
    impl UserInputTransport for NoInteraction {
        fn can_request_user_input(&self) -> bool {
            false
        }
        async fn request_user_input(&self, _: UserInputRequest) -> Result<UserInputResponse> {
            unreachable!()
        }
    }

    #[derive(Debug, Clone, Copy, PartialEq)]
    enum Path {
        Single,
        Queued,
        Continuation,
    }
    #[tokio::test]
    async fn send_identity_matrix() {
        use Path::*;
        use Step::*;
        // name / mailbox activity / incoming responses / expected result /
        // delivered messages / primary identity / cancel target / discarded
        type Case = (
            &'static str,
            Path,
            &'static [Step],
            &'static str,
            u64,
            Option<usize>,
            Option<usize>,
            bool,
        );
        let cases: &[Case] = &[
            (
                "ack-first",
                Continuation,
                &[A, LateA, Anonymous, AckC, B],
                "B",
                2,
                Some(1),
                None,
                false,
            ),
            (
                "ack-last",
                Continuation,
                &[A, B, AckC],
                "B",
                2,
                Some(1),
                None,
                false,
            ),
            (
                "full-first",
                Continuation,
                &[A, FinalC, B],
                "C",
                2,
                Some(1),
                None,
                false,
            ),
            (
                "full-last",
                Continuation,
                &[A, B, FinalC],
                "C",
                2,
                Some(1),
                None,
                false,
            ),
            (
                "rejected",
                Continuation,
                &[A, RejectC],
                "subagent child rejected agent-control message: rejected",
                0,
                Some(1),
                None,
                true,
            ),
            (
                "before-ack",
                Continuation,
                &[A, CancelWithPendingC],
                "cancelled",
                0,
                Some(1),
                None,
                true,
            ),
            (
                "after-ack",
                Continuation,
                &[A, CancelAfterAckC, Anonymous, LateA, CanceledB],
                "cancelled",
                1,
                Some(1),
                Some(1),
                false,
            ),
            (
                "tail-write",
                Continuation,
                &[A],
                "C write failed",
                0,
                None,
                None,
                true,
            ),
            (
                "fresh",
                Single,
                &[Anonymous, A],
                "A",
                0,
                Some(0),
                None,
                false,
            ),
            ("resume", Single, &[A], "A", 0, Some(0), None, false),
            ("rotate", Single, &[A], "A", 0, Some(0), None, false),
            (
                "bootstrap",
                Single,
                &[],
                "session failed",
                0,
                None,
                None,
                true,
            ),
            (
                "first-write",
                Single,
                &[],
                "A write failed",
                0,
                None,
                None,
                true,
            ),
            (
                "rejected-primary",
                Single,
                &[LateA],
                "subagent child turn failed: rejected",
                0,
                Some(0),
                None,
                true,
            ),
            (
                "empty-primary",
                Single,
                &[MissingA],
                "subagent child returned an empty Send output",
                0,
                Some(0),
                None,
                true,
            ),
            (
                "invalid-primary",
                Single,
                &[InvalidA],
                "subagent child returned an invalid Send output",
                0,
                Some(0),
                None,
                true,
            ),
            (
                "cancel-first",
                Single,
                &[Cancel, Anonymous, CanceledA],
                "cancelled",
                0,
                Some(0),
                Some(0),
                false,
            ),
            (
                "queued-ack-after",
                Queued,
                &[A, AckB],
                "A",
                1,
                Some(0),
                None,
                false,
            ),
            (
                "queued-ack-before",
                Queued,
                &[AckB, A],
                "A",
                1,
                Some(0),
                None,
                false,
            ),
            (
                "queued-full-after",
                Queued,
                &[A, B],
                "B",
                1,
                Some(0),
                None,
                false,
            ),
            (
                "queued-full-before",
                Queued,
                &[B, A],
                "B",
                1,
                Some(0),
                None,
                false,
            ),
            (
                "queued-invalid",
                Queued,
                &[BadAckB],
                "subagent child returned an invalid steering acknowledgement",
                0,
                Some(0),
                None,
                true,
            ),
            (
                "queued-missing",
                Queued,
                &[MissingB],
                "subagent child returned an empty agent-control response",
                0,
                Some(0),
                None,
                true,
            ),
            (
                "queued-cancel",
                Queued,
                &[AckB, Cancel, Anonymous, CanceledA],
                "cancelled",
                1,
                Some(0),
                Some(0),
                false,
            ),
            (
                "continuation-write",
                Continuation,
                &[A],
                "B write failed",
                0,
                None,
                None,
                true,
            ),
            (
                "two-continuations",
                Continuation,
                &[A, AckC, FinishAndAddD, B, LateA, D],
                "D",
                3,
                Some(3),
                None,
                false,
            ),
            (
                "cancel-second",
                Continuation,
                &[
                    A,
                    AckC,
                    FinishAndAddD,
                    Cancel,
                    Anonymous,
                    LateA,
                    B,
                    CanceledD,
                ],
                "cancelled",
                2,
                Some(3),
                Some(3),
                false,
            ),
            (
                "role-timeout",
                Continuation,
                &[A, AckC, Wait, Anonymous, LateA, CanceledB],
                "timeout",
                1,
                Some(1),
                Some(1),
                false,
            ),
            (
                "tail-stall",
                Continuation,
                &[A],
                "timeout",
                0,
                None,
                None,
                true,
            ),
        ];
        for &(name, path, replies, expected, delivered, active, cancel_target, killed) in cases {
            let mailbox = Arc::new(ChildMailbox::default());
            if path == Queued {
                assert_eq!(mailbox.enqueue(message("B")).unwrap(), 1);
            }
            let token = CancellationToken::new();
            let parent =
                AgentTurnAttribution::new(new_session_id(), new_thread_id(), new_turn_id());
            let ctx = PeerTurnContext {
                parent,
                scope: ExecutionScope::fresh(token.clone()),
                events: Arc::new(EventEmitter::new(Arc::new(AtFirstBinding(
                    (path == Continuation).then(|| mailbox.clone()),
                )))),
                approval: Arc::new(NoInteraction),
                user_input: Arc::new(NoInteraction),
            };
            let forwarder = ChildEventForwarder {
                ctx: &ctx,
                child_thread_id: new_thread_id(),
                role: "worker".into(),
                source_attribution: ExecutionAttribution::for_turn(
                    ctx.scope.execution_id,
                    parent.session_id,
                    parent.thread_id,
                    parent.turn_id,
                ),
            };
            let reused = matches!(name, "resume" | "rotate");
            let mut leased = PooledChild {
                used: reused,
                child: Script {
                    session: AppSubagentSession {
                        session_id: new_session_id(),
                        session_dir: "synthetic".into(),
                    },
                    token,
                    ids: vec![],
                    replies: replies.iter().copied().collect(),
                    cancel_target: None,
                    killed: false,
                    name,
                    mailbox: mailbox.clone(),
                    budgets: vec![],
                    log: vec![],
                },
            };
            let timeout_ms = matches!(name, "role-timeout" | "tail-stall").then_some(100);
            let runner = RunnerInner {
                roles: [(
                    "worker".to_owned(),
                    Role {
                        config: Config { timeout_ms },
                    },
                )]
                .into(),
                cancel_grace: Duration::from_secs(5),
            };
            let mut tracker = TurnTracker::new(None);
            let outcome = runner
                .run_leased_turn(
                    &AgentProfile::new("worker", "synthetic"),
                    "A".into(),
                    &forwarder,
                    &mut tracker,
                    &mut leased,
                    &mailbox,
                    name == "resume",
                    reused.then_some(&crate::core::ModelConfig),
                )
                .await;
            let actual = match outcome {
                Ok(TurnEnd::Completed(text)) => text,
                Ok(TurnEnd::Interrupted(AgentLifecycleStatus::Cancelled)) => "cancelled".to_owned(),
                Ok(TurnEnd::Interrupted(AgentLifecycleStatus::TimedOut)) => "timeout".to_owned(),
                Ok(TurnEnd::Interrupted(other)) => panic!("unexpected {other:?}"),
                Err(e) => {
                    assert_eq!(e.to_string(), expected, "{name}");
                    format!("{e:#}")
                }
            };
            let peer = leased.child;
            let n = match (path, name) {
                (_, "bootstrap") => 0,
                (Single, _) => 1,
                (Queued, _) | (_, "continuation-write") => 2,
                (_, "two-continuations" | "cancel-second") => 4,
                (Continuation, _) => 3,
            };
            assert_eq!(peer.ids.len(), n, "{name}");
            assert!(
                peer.replies.is_empty(),
                "{name}: unconsumed replies {:?}",
                peer.replies
            );
            assert_eq!(
                tracker.active_send_id.as_ref(),
                active.map(|i| &peer.ids[i]),
                "{name}"
            );
            assert_eq!(
                tracker.message_delivery.is_settled(),
                name != "before-ack",
                "{name}"
            );
            assert_eq!(
                tracker.session_bound,
                path == Continuation || replies.contains(&A),
                "{name}"
            );
            assert_eq!(
                (tracker.delivered_messages, tracker.iterations),
                (delivered, 0),
                "{name}"
            );
            assert_eq!(
                (peer.cancel_target, peer.killed),
                (cancel_target, killed),
                "{name}"
            );
            let mut budgets = vec![(timeout_ms.is_some(), true)];
            if cancel_target.is_some() {
                budgets.push((true, false));
            }
            budgets.push((false, false));
            assert_eq!(peer.budgets, budgets, "{name}");
            if name == "rotate" {
                assert_eq!(peer.log[..2], ["rotate", "model"]);
            } else {
                assert_eq!(peer.log[0], "ensure");
            }
            if name != "invalid-primary" {
                assert_eq!(actual, expected, "{name}");
            }
            let row = serde_json::json!({"name":name,"result":actual,
                "delivered":tracker.delivered_messages,"bound":tracker.session_bound,
                "settled":tracker.message_delivery.is_settled(),"iterations":tracker.iterations,
                "active":tracker.active_send_id.as_ref().map(|id| peer.ids.iter().position(|i|i==id).unwrap()),
                "cancel":peer.cancel_target,"kill":peer.killed,"io":peer.log,"budgets":peer.budgets});
            println!("ARCH48 {row}");
        }
    }
}
