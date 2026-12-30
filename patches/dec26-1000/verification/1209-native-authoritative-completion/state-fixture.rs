    #[test]
    fn final_text_and_reasoning_correct_long_streams_without_retaining_old_capacity() {
        let mut state = State::default();
        let session = SessionID::from("ses_correction");
        let id = SessionMessageID("msg_correction".into());
        let assistant = SessionMessageAssistant {
            id: id.clone(),
            r#type: tag::Assistant,
            content: vec![
                SessionMessageAssistantContentItem::Text(SessionMessageAssistantText {
                    r#type: tag::Text,
                    text: "x".repeat(4 * 1024 * 1024),
                    ..Default::default()
                }),
                SessionMessageAssistantContentItem::Reasoning(SessionMessageAssistantReasoning {
                    r#type: tag::Reasoning,
                    text: "y".repeat(4 * 1024 * 1024),
                    native: None,
                    time: Some(SessionMessageShellTime { created: 1.0, completed: None }),
                }),
            ],
            ..Default::default()
        };
        state.transcript_mut(&session).append(SessionMessageInfo::Assistant(assistant));
        let data = SessionTextEndedData {
            session_id: session.clone(),
            assistant_message_id: id.clone(),
            ordinal: 0,
            text: "final text 🙂".into(),
            native: None,
        };
        state.on_text_ended(&data);
        let event: V2Event = serde_json::from_value(serde_json::json!({
            "id": "evt_reasoning_ended",
            "created": 9,
            "type": "session.reasoning.ended",
            "durable": { "aggregateID": session.as_str(), "seq": 1, "version": 1 },
            "data": {
                "sessionID": session.as_str(),
                "assistantMessageID": id.as_str(),
                "ordinal": 1,
                "text": "final reasoning 🙂"
            }
        })).unwrap();
        let V2Event::SessionReasoningEnded(event) = event else { panic!("reasoning completion") };
        state.on_reasoning_ended(&event);
        let SessionMessageInfo::Assistant(assistant) = &state.messages(&session)[0] else { panic!("assistant") };
        let SessionMessageAssistantContentItem::Text(text) = &assistant.content[0] else { panic!("text") };
        assert_eq!(text.text, data.text);
        assert!(text.text.capacity() < 1024);
        let SessionMessageAssistantContentItem::Reasoning(reasoning) = &assistant.content[1] else { panic!("reasoning") };
        assert_eq!(reasoning.text, "final reasoning 🙂");
        assert!(reasoning.text.capacity() < 1024);
        assert_eq!(reasoning.time.as_ref().unwrap().created, 1.0);
        assert_eq!(reasoning.time.as_ref().unwrap().completed, Some(9.0));
    }
