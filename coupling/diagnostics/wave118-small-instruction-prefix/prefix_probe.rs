use crate::domain::{CacheHints, ModelRef};
use crate::measured;
use crate::model_standard::{
    CanonicalMessage, CanonicalModelRequest, InstructionBlock, InstructionKind, MessageRole,
};
use serde_json::{Value, json};
use std::{hint::black_box, io::Write};

fn block(choice: usize, index: usize) -> InstructionBlock {
    let (text, priority) = match choice {
        0 => ("".to_owned(), 0),
        1 => ("\t\n\u{2003}\u{3000}\r".to_owned(), 255),
        2 => (format!(" {index} 🦀 "), 100),
        3 => (format!("\n {index} 🪱 \u{2003}"), 100),
        4 => (format!("prefix {index} 漢字"), 255),
        5 => (format!("suffix {index}"), 0),
        6 => (format!("a{index}\0b"), 95),
        _ => (format!(" {index} \r\n\rcache\n"), 80),
    };
    InstructionBlock::new(InstructionKind::Developer, text, priority)
}

fn body_bytes(body: anyhow::Result<Value>) -> Value {
    match body {
        Ok(body) => json!(serde_json::to_string(&body).unwrap()),
        Err(error) => json!({"error":error.to_string()}),
    }
}

#[test]
fn output_matches_stable_reference_and_both_request_bodies() {
    let mut file = std::fs::File::create(std::env::var_os("INSTRUCTION_WIRE").unwrap()).unwrap();
    let mut checked = 0usize;
    let mut check = |instructions: Vec<InstructionBlock>, legacy: usize, cache: bool| {
        let mut checked_parts: Vec<_> = instructions
            .iter()
            .filter(|block| !block.text.trim().is_empty())
            .collect();
        checked_parts.sort_by_key(|block| std::cmp::Reverse(block.priority));
        let expected = checked_parts
            .iter()
            .map(|block| block.text.as_str())
            .collect::<Vec<_>>()
            .join("\n\n");
        let actual = super::context_render::instruction_text(&instructions);
        assert_eq!(actual, expected);

        let mut messages: Vec<_> = [" legacy A ", "", "legacy 🦀"]
            .into_iter()
            .take(legacy)
            .map(|text| CanonicalMessage::text(MessageRole::System, text))
            .collect();
        messages.push(CanonicalMessage::text(MessageRole::User, "question"));
        let req = CanonicalModelRequest::new(ModelRef::new("fixture", "fixture"), messages)
            .with_instructions(instructions)
            .with_cache(CacheHints::new(cache, false).with_routing_key("fixture"));
        serde_json::to_writer(
            &mut file,
            &json!([
                actual,
                body_bytes(super::openai::fixture(&req)),
                body_bytes(super::anthropic::fixture(&req)),
            ]),
        )
        .unwrap();
        file.write_all(b"\n").unwrap();
        checked += 1;
    };
    for n in 0..=4 {
        for raw in 0..8u32.pow(n as u32) {
            check(
                (0..n)
                    .map(|i| block(((raw >> (3 * i)) & 7) as usize, i))
                    .collect(),
                (raw as usize + n) % 4,
                raw % 2 == 0,
            );
        }
    }
    for n in [5, 6, 7, 8, 16, 31, 32, 41, 1024] {
        for seed in 0..32 {
            check(
                (0..n)
                    .map(|i| block((i * 7 + seed * 3 + i / 7) % 8, i))
                    .collect(),
                seed % 4,
                seed % 2 == 0,
            );
        }
    }
    for n in [2, 3, 4, 5, 8] {
        let mut blocks: Vec<_> = (0..1024).map(|i| block(i % 2, i)).collect();
        for i in 0..n {
            blocks.insert(i * 10, block(2 + i % 6, i));
        }
        check(blocks, 0, true);
    }
    println!("exact instruction/pair of request wire fixtures={checked}");
}

#[test]
fn allocator_charges() {
    for (n, blank_blocks) in [
        (0, 0),
        (1, 0),
        (2, 0),
        (3, 0),
        (4, 0),
        (5, 0),
        (12, 0),
        (2, 1024),
        (4, 1024),
        (5, 1024),
    ] {
        let mut instructions = (0..n)
            .map(|i| {
                InstructionBlock::new(
                    InstructionKind::Developer,
                    "fixture instruction ".repeat(51 + i),
                    (i % 3) as u8 * 50,
                )
            })
            .collect::<Vec<_>>();
        instructions.extend((0..blank_blocks).map(|i| block(i % 2, i)));
        let (prefix, calls, bytes) =
            measured(|| super::context_render::instruction_text(black_box(&instructions)));
        println!(
            "prefix {n} nonblank {blank_blocks} blank: bytes={} allocations={calls} requested={bytes}",
            prefix.len()
        );
        if n <= 5 && blank_blocks == 0 {
            let req = CanonicalModelRequest::new(
                ModelRef::new("fixture", "fixture"),
                vec![CanonicalMessage::text(MessageRole::User, "question")],
            )
            .with_instructions(instructions);
            let (oa, oc, ob) = measured(|| super::openai::fixture(black_box(&req)));
            let (an, ac, ab) = measured(|| super::anthropic::fixture(black_box(&req)));
            assert!(oa.is_ok() && an.is_ok());
            println!(
                "request {n}: responses {oc} calls/{ob} bytes; messages {ac} calls/{ab} bytes"
            );
        }
    }
}
