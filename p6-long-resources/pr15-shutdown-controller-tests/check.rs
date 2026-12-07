#![allow(dead_code, unused_imports)]
pub use proteus_contracts::{contracts, domain};

mod agent_control {
    mod history;
    fn retain_summary(text: String, max_bytes: usize) -> String {
        if text.capacity() <= max_bytes { return text; }
        text[..text.floor_char_boundary(max_bytes)].to_owned()
    }
    mod collaboration {
        mod control;
        use control::CollaborationControl;
        use crate::{
            contracts::{AgentControlHandle,AgentControlMessage,AgentControlRequest,AgentControlResult,
                AgentControlToolHost,AgentLifecycleStatus,CancellationToken},
            domain::{SessionId,new_call_id,new_session_id,new_thread_id},
        };
        use anyhow::Result;
        use std::{sync::Arc,time::Duration};

        struct Host {
            id: SessionId,
            cancelled: CancellationToken,
            finish: CancellationToken,
        }
        impl Host {
            fn new() -> Arc<Self> {
                Arc::new(Self {id: new_session_id(), cancelled: CancellationToken::new(),
                    finish: CancellationToken::new()})
            }
        }
        #[async_trait::async_trait]
        impl AgentControlToolHost for Host {
            fn session_id(&self) -> Option<SessionId> { Some(self.id) }
            async fn run_agent(&self, _:AgentControlRequest) -> Result<AgentControlResult> { unreachable!() }
            async fn spawn_agent(&self, _:AgentControlRequest) -> Result<AgentControlHandle> { unreachable!() }
            async fn wait_agent(&self, _: &AgentControlHandle) -> Result<AgentControlResult> {
                self.finish.cancelled().await;
                Ok(AgentControlResult::new("answer",AgentLifecycleStatus::Cancelled))
            }
            async fn cancel_agent(&self, _: &AgentControlHandle) -> Result<()> {
                self.cancelled.cancel();
                Ok(())
            }
            async fn send_agent(&self, _: &AgentControlHandle,_:AgentControlMessage) -> Result<()> { unreachable!() }
        }

        fn attach(control:&CollaborationControl, host:Arc<Host>) {
            let r=control.reserve(host.id,"peer","fixture").unwrap();
            let h=AgentControlHandle::new(new_call_id(),"fixture",new_thread_id());
            assert!(!control.attach(host.id,&r.path,r.generation,h.clone(),host.clone()).unwrap());
            let control=control.clone();
            tokio::spawn(async move {
                let result=host.wait_agent(&h).await;
                control.complete(host.id,&r.path,r.generation,result);
            });
        }

        #[tokio::test]
        async fn returns_only_after_monitor_and_does_not_drain() {
            let c=CollaborationControl::default();
            let a=Host::new();
            let b=Host::new();
            attach(&c,a.clone());
            attach(&c,b.clone());
            let done=tokio::spawn({let c=c.clone(); let id=a.id; async move {c.quiesce_session(id).await}});
            tokio::time::timeout(Duration::from_secs(2),a.cancelled.cancelled()).await.unwrap();
            assert!(!done.is_finished());
            assert!(!b.cancelled.is_cancelled());
            a.finish.cancel();
            tokio::time::timeout(Duration::from_secs(2),done).await.unwrap().unwrap().unwrap();
            c.quiesce_session(a.id).await.unwrap();
            let rows=c.drain_completions(a.id).unwrap();
            assert_eq!(rows.len(),1);
            assert_eq!(rows[0].status,AgentLifecycleStatus::Cancelled);
            assert!(c.drain_completions(a.id).unwrap().is_empty());
            assert!(c.drain_completions(b.id).unwrap().is_empty());
            assert!(!b.cancelled.is_cancelled());
        }

        #[tokio::test]
        async fn pending_attach_is_not_a_success() {
            let c=CollaborationControl::default();
            let a=Host::new();
            let r=c.reserve(a.id,"peer","fixture").unwrap();
            assert!(c.quiesce_session(a.id).await.is_err());
            let h=AgentControlHandle::new(new_call_id(),"fixture",new_thread_id());
            assert!(c.attach(a.id,&r.path,r.generation,h,a.clone()).unwrap());
            assert!(c.drain_completions(a.id).unwrap().is_empty());
        }
    }
}
