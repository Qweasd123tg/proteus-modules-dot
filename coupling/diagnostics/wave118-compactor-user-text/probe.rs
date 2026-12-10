#[cfg(test)]
mod wave118_selection_oracle {
    use super::*;
    use proteus_contracts::{
        domain::{MessageId, PartId},
        model_standard::MessagePhase,
    };
    use std::{
        alloc::{GlobalAlloc, Layout, System},
        io::Write,
        sync::atomic::{AtomicBool, AtomicUsize, Ordering::Relaxed},
    };

    struct CountAlloc;
    #[global_allocator]
    static GLOBAL: CountAlloc = CountAlloc;
    static ACTIVE: AtomicBool = AtomicBool::new(false);
    static ALLOC: AtomicUsize = AtomicUsize::new(0);
    static REALLOC: AtomicUsize = AtomicUsize::new(0);
    static BYTES: AtomicUsize = AtomicUsize::new(0);

    unsafe impl GlobalAlloc for CountAlloc {
        unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
            if ACTIVE.load(Relaxed) {
                ALLOC.fetch_add(1, Relaxed);
                BYTES.fetch_add(layout.size(), Relaxed);
            }
            unsafe { System.alloc(layout) }
        }
        unsafe fn realloc(&self, ptr: *mut u8, layout: Layout, size: usize) -> *mut u8 {
            if ACTIVE.load(Relaxed) {
                REALLOC.fetch_add(1, Relaxed);
                BYTES.fetch_add(size, Relaxed);
            }
            unsafe { System.realloc(ptr, layout, size) }
        }
        unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
            unsafe { System.dealloc(ptr, layout) }
        }
    }

    fn measured<T>(f: impl FnOnce() -> T) -> (T, usize, usize, usize) {
        ALLOC.store(0, Relaxed);
        REALLOC.store(0, Relaxed);
        BYTES.store(0, Relaxed);
        ACTIVE.store(true, Relaxed);
        let value = f();
        ACTIVE.store(false, Relaxed);
        (value, ALLOC.load(Relaxed), REALLOC.load(Relaxed), BYTES.load(Relaxed))
    }

    fn text(text: impl Into<String>) -> ContentPart {
        ContentPart::Text { text: text.into() }
    }

    fn with_fixed_ids(mut message: CanonicalMessage, i: u128) -> CanonicalMessage {
        message.id = MessageId::from_u128(i);
        for (slot, part) in message.parts.iter_mut().enumerate() {
            part.part_id = PartId::from_u128(100_000_000 + (i << 8) + slot as u128);
        }
        message
    }

    fn normalized(
        messages: &[CanonicalMessage],
        mut selected: SelectedUserMessages,
    ) -> (Vec<CanonicalMessage>, Vec<CompactionUserMessageReplacement>) {
        for (n, replacement) in selected.replacements.iter_mut().enumerate() {
            assert_ne!(replacement.source_message_id, replacement.replacement_message_id);
            assert!(messages.iter().any(|m| m.id == replacement.source_message_id));
            assert!(!messages.iter().any(|m| m.id == replacement.replacement_message_id));
            let message = selected.messages.iter_mut()
                .find(|m| m.id == replacement.replacement_message_id)
                .expect("map must point to exactly the new message");
            let i = n as u128 + 10_000_000;
            message.id = MessageId::from_u128(i);
            for (slot, part) in message.parts.iter_mut().enumerate() {
                assert_eq!(part.provenance, PartProvenance::Compactor);
                assert_eq!(part.scope, PartScope::Conversation);
                assert!(!messages.iter().flat_map(|m| m.parts.iter()).any(|p| p.part_id == part.part_id));
                part.part_id = PartId::from_u128(100_000_000 + (i << 8) + slot as u128);
            }
            replacement.replacement_message_id = message.id;
        }
        (selected.messages, selected.replacements)
    }

    #[test]
    fn wave118_marker_selection_and_allocation() {
        let mut output = std::io::BufWriter::new(std::fs::File::create(
            std::env::var_os("W118_ORACLE_FILE").expect("set output location"),
        ).unwrap());
        let cases = [
            text(""),
            text("　 \n"),
            text("Вопрос 🦀"),
            text("<turn_aborted>"),
            text("　 <turn_aborted>after"),
            text(SUMMARY_PREFIX),
            text(format!("{SUMMARY_PREFIX}\n")),
            text(format!("{SUMMARY_PREFIX}\r\n")),
            ContentPart::FileRef { path: "prefix 🦀.rs".into(), content: Some("fn a() { }".into()) },
            ContentPart::FileRef { path: "metadata-only.rs".into(), content: None },
            ContentPart::Reasoning { text: "trace only".into(), signature: None },
            ContentPart::Image { image: proteus_contracts::domain::ImageRef {
                id: "img-a".into(), name: "image.png".into(), mime_type: "image/png".into(), path: "/synthetic/img-a".into(),
            } },
        ];
        let first = with_fixed_ids(CanonicalMessage::text(MessageRole::User, "first"), 1);
        let last = with_fixed_ids(CanonicalMessage::text(MessageRole::User, "last"), 3);
        let mut trials = 0;
        for a in &cases {
            for b in &cases {
                for (role, scope_a, scope_b) in [
                    (MessageRole::User, PartScope::Conversation, PartScope::Conversation),
                    (MessageRole::User, PartScope::Request, PartScope::Request),
                    (MessageRole::User, PartScope::Request, PartScope::Conversation),
                    (MessageRole::Assistant, PartScope::Conversation, PartScope::Conversation),
                ] {
                    let fixture = with_fixed_ids(CanonicalMessage::from_parts(
                        role,
                        vec![
                            CanonicalPart::new(PartProvenance::Runtime, scope_a, a.clone()),
                            CanonicalPart::new(PartProvenance::Runtime, scope_b, b.clone()),
                        ],
                    ).with_phase(MessagePhase::FinalAnswer).with_name("fixture 🦀")
                    .with_tool_call_id("call-local".into())
                    .with_metadata(serde_json::json!({"alpha": [1, false], "β": "Ж"})), 2);
                    let is_real = is_real_user_message(&fixture);
                    let input = [first.clone(), fixture, last.clone()];
                    for budget in [0, 1, 2, 4, 16, 1844, 1846, usize::MAX] {
                        let local = select_recent_user_messages(&input, budget);
                        let remote = crate::remote_history::select_recent_users(&input, budget);
                        serde_json::to_writer(&mut output, &(
                            budget, is_real, normalized(&input, local), normalized(&input, remote)
                        )).unwrap();
                        writeln!(&mut output).unwrap();
                        trials += 1;
                    }
                }
            }
        }
        output.flush().unwrap();
        println!("scenarios={trials} paths=local,remote");
        for count in [1, 8, 64] {
            let template = CanonicalMessage::new(MessageRole::User, vec![
                text("Кратко, просмотри исходники 🦀"),
                ContentPart::FileRef { path: "src/example.rs".into(), content: Some("я🍀ab\n".repeat(768)) },
                text("then say why."),
            ]);
            let messages = (0..count).map(|i| with_fixed_ids(template.clone(), 1+i))
                .collect::<Vec<_>>();
            let (local, a, r, bytes) = measured(|| select_recent_user_messages(&messages, usize::MAX));
            assert_eq!(local.messages, messages);
            assert!(local.replacements.is_empty());
            let (remote, ra, rr, rb) = measured(|| crate::remote_history::select_recent_users(&messages, usize::MAX));
            assert_eq!(remote.messages, messages);
            assert!(remote.replacements.is_empty());
            println!("rows={count} local alloc={a} realloc={r} bytes={bytes} remote alloc={ra} realloc={rr} bytes={rb}");
        }
    }
}
