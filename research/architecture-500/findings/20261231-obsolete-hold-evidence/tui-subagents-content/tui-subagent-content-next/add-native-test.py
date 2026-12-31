from pathlib import Path
import subprocess,difflib
d=Path('<PHASE_ROOT>/tui-subagent-content-next')
p='packages/cli-rs/crates/store/src/driver/mod.rs'
file=d/'after'/p
s=file.read_text()
old='''    #[test]
    fn raw_tool_input_size_gate_preserves_decoded_threshold() {'''
assert s.count(old)==1
test='''    #[test]
    fn content_handoff_is_never_certified_inside_an_enclosing_batch() {
        use crate::Changes;
        use opencode_api::generated::{SessionID, SessionInfo};
        use serde_json::{Value, json};
        let (_runtime, data) = data();
        let session = SessionID("ses_content".into());
        data.remember(SessionInfo { id: session.clone(), ..Default::default() });
        let payload = |kind: &str, event: &str, extra: Value| {
            let mut body = json!({ "sessionID": session, "assistantMessageID": "msg_content" });
            body.as_object_mut().unwrap().extend(extra.as_object().unwrap().clone());
            Payload::read(json!({
                "id": event, "created": 1, "type": kind,
                "durable": { "aggregateID": session, "seq": 1, "version": 1 }, "data": body,
            }).to_string(), &Wanted::default()).unwrap()
        };
        data.apply([
            payload("session.step.started", "evt_step", json!({
                "agent": "build", "model": { "providerID": "p", "id": "m" }, "started": 1,
            })),
            payload("session.text.started", "evt_text", json!({ "ordinal": 0 })),
        ]);
        let mut dirty = Dirty::default();
        let (before, certified) = data.take_changes_certified(&mut dirty);
        assert!(certified);

        // This mirrors the unlocked, still-open interval of write_effects.
        // The real delta below applies through a nested write_effects and cannot flush it.
        data.lock().batch += 1;
        data.apply([payload("session.text.delta", "evt_open", json!({ "ordinal": 0, "delta": "a" }))]);
        assert_eq!(data.flushed_revision(), None);
        let (same, certified) = data.take_changes_certified(&mut dirty);
        assert_eq!(same, before);
        assert!(!certified);
        assert!(Changes::new(&dirty, &data).content_handoff().is_none());
        assert!(Changes::with_handoff(&dirty, &data, before, same).content_handoff().is_none());

        let mut store = data.lock();
        store.batch -= 1;
        data.flush(store);
        data.apply([payload("session.text.delta", "evt_flushed", json!({ "ordinal": 0, "delta": "b" }))]);
        let (next, certified) = data.take_changes_certified(&mut dirty);
        assert!(certified && next > same);
        assert_eq!(Changes::with_handoff(&dirty, &data, same, next).content_handoff(), Some((same, next)));
    }

'''+old
(d/'candidate-before-native-test.patch').write_bytes((d/'candidate.patch').read_bytes())
file.write_text(s.replace(old,test,1))
paths=['packages/cli-rs/crates/'+tail for tail in ['store/src/changes.rs','tui/src/composer/mod.rs','tui/src/composer/subagents.rs','tui/src/routes/session/mod.rs','tui/src/app.rs','store/src/driver/mod.rs']]
patch=''
for path in paths:
    pre=subprocess.check_output(['git','hash-object',str(d/'before'/path)],text=True).strip()
    post=subprocess.check_output(['git','hash-object',str(d/'after'/path)],text=True).strip()
    patch+=f'diff --git a/{path} b/{path}\nindex {pre}..{post} 100644\n'
    patch+=''.join(difflib.unified_diff((d/'before'/path).read_text().splitlines(True),(d/'after'/path).read_text().splitlines(True),f'a/{path}',f'b/{path}'))
    print(path,pre,post)
(d/'candidate.patch').write_text(patch)
