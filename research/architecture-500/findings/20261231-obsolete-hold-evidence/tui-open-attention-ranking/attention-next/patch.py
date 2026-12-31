from pathlib import Path
import subprocess,difflib
d=Path('<PHASE_ROOT>/tui-open-attention-next')
t=d.joinpath('tabs.new').read_text()
test="""    #[test]
    fn picker_attention_tracks_published_request_lists_and_family_priority() {
        use opencode_api::client::Client;
        use opencode_api::generated::{SessionInfo, V2Event};
        use opencode_api::memory::Memory;
        use opencode_store::{Data, Options};

        let runtime = tokio::runtime::Builder::new_multi_thread().worker_threads(1).enable_all().build().unwrap();
        let data = Data::new(
            Client::with_transport("http://localhost:4096", Arc::new(Memory::new(Vec::new()))).unwrap(),
            Options { directory: "/work".into(), ..Default::default() },
            runtime.handle().clone(),
            || Ok(()),
        );
        let root = SessionID::from("ses_root");
        let child = SessionID::from("ses_child");
        let other = SessionID::from("ses_other");
        let global = SessionID::from("global");
        for (id, parent_id) in [(root.clone(), None), (child.clone(), Some(root.clone())), (other.clone(), None)] {
            data.remember(SessionInfo {
                id,
                parent_id,
                location: opencode_api::generated::LocationPublicRef { directory: "/work".into() },
                ..Default::default()
            });
        }
        let event = |seq, kind, body| {
            data.apply([serde_json::from_value::<V2Event>(json!({
                "id": format!("evt_{seq}"), "created": seq, "type": kind,
                "location": { "directory": "/work" }, "data": body
            })).unwrap()]);
        };
        let check = |waiting, want| {
            data.read(|state| {
                assert_eq!(state.has_waiting_requests(), waiting);
                assert_eq!(session_attention(state, &root), want);
                assert_eq!(session_attention(state, &child), want);
                assert_eq!(session_attention(state, &other), None);
                assert_eq!(session_attention(state, &global), None);
            });
        };
        check(false, None);
        event(1, "form.created", json!({"form": {"id": "frm_child", "sessionID": child, "title": "Choose", "fields": []}}));
        check(true, Some(Attention::Question));
        event(2, "permission.asked", json!({"id": "per_child", "sessionID": child, "action": "read", "resources": ["a"]}));
        check(true, Some(Attention::Permission));
        event(3, "permission.replied", json!({"sessionID": child, "requestID": "per_child", "reply": "once"}));
        check(true, Some(Attention::Question));
        event(4, "form.cancelled", json!({"id": "frm_child", "sessionID": child}));
        check(false, None);
        event(5, "form.created", json!({"form": {"id": "frm_global", "sessionID": global, "title": "Choose", "fields": []}}));
        check(true, None);
        event(6, "form.cancelled", json!({"id": "frm_global", "sessionID": global}));
        check(false, None);
    }

"""
marker='    #[test]\n    fn the_last_offscreen_permission_reply_releases_its_transcript()'
assert marker in t
(d/'tabs.final').write_text(t.replace(marker,test+marker,1))
