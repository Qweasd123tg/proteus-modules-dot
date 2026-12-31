use opencode_api_types::*;
use serde_json::json;
    fn assistant(id: &str, content: serde_json::Value, finish: Option<&str>) -> serde_json::Value {
        let mut message = json!({
            "id": id, "type": "assistant", "agent": "build",
            "model": { "providerID": "p", "id": "m" }, "time": { "created": 1 }, "content": content,
        });
        if let Some(finish) = finish {
            message["finish"] = json!(finish);
            message["tokens"] = json!({ "input": 1, "output": 1, "reasoning": 0, "cache": { "read": 0, "write": 0 } });
        }
        message
    }


fn main() {
        let session = SessionID("ses_usage".into());
        let tokens = json!({ "input": 0, "output": 0, "reasoning": 0, "cache": { "read": 0, "write": 0 } });
        let location = json!({ "directory": "/work", "project": { "id": "project", "directory": "/work", "canonical": "/work" } });
        let info = json!({
            "id": session, "projectID": "project", "cost": 0, "tokens": tokens,
            "time": { "created": 1, "updated": 1 }, "location": { "directory": "/work" },
        });
        let mut content: Vec<_> = (0..300).map(|i| json!({
            "type": "tool", "id": format!("call_usage_{i}"), "name": "read_file",
            "time": { "created": 1, "ran": 1, "completed": 2 }, "executed": true,
            "state": { "status": "completed", "input": { "path": "fixture.txt" },
                       "content": [{ "type": "text", "text": "fixture" }] }
        })).collect();
        content.push(json!({ "type": "text", "text": "visible usage tail" }));
        let mut history = vec![assistant("msg_usage_live", json!(content), None)];
        history.extend((0..59).map(|index| json!({
            "id": format!("msg_usage_{index}"), "type": "user", "text": "previous prompt",
            "time": { "created": 1 }
        })));
        let usage = |cost: u32| -> V2Event { serde_json::from_value(json!({
            "id": format!("evt_usage_{cost}"), "created": cost + 5, "type": "session.usage.updated",
            "location": { "directory": "/work" },
            "data": { "sessionID": session, "cost": cost, "tokens": tokens }
        })).unwrap() };
        let metadata: V2Event = serde_json::from_value(json!({
            "id": "evt_usage_metadata", "created": 8, "type": "session.metadata.updated",
            "durable": { "aggregateID": session, "seq": 100, "version": 1 },
            "location": { "directory": "/work" },
            "data": { "sessionID": session, "metadata": { "fixture": true } }
        })).unwrap();

let loc: LocationPublicInfo = serde_json::from_value(location).unwrap();
let sess: SessionInfo = serde_json::from_value(info).unwrap();
let page: SessionMessagesResponse = serde_json::from_value(json!({"data":history,"cursor":{}})).unwrap();
assert_eq!(page.data.len(),60);
match &page.data[0] { SessionMessageInfo::Assistant(a)=>assert_eq!(a.content.len(),301), _=>panic!("wrong assistant") }
assert!(matches!(usage(1), V2Event::SessionUsageUpdated(_)));
assert!(matches!(metadata, V2Event::SessionMetadataUpdated(_)));
println!("location, session, 60-row page with 301 parts, usage and metadata event decoded");
}
