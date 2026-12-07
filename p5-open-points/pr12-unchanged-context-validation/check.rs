#![allow(dead_code)]
pub use proteus_contracts::{domain, model_standard};
use proteus_contracts::contracts::{ContextPreparationInput, ContextPreparationOutput};
use domain::new_message_id;
use model_standard::{CanonicalMessage, ContentPart, MessageRole};
use std::{
    alloc::{GlobalAlloc, Layout, System},
    cell::Cell,
    hint::black_box,
};

#[path = "baseline.rs"]
mod baseline;
#[path = "candidate.rs"]
mod candidate;

struct Counting;
thread_local! {
    static MEASUREMENT: Cell<Option<(usize, usize)>> = const { Cell::new(None) };
}
fn count(size: usize) {
    let _ = MEASUREMENT.try_with(|c| {
        if let Some((n, bytes)) = c.get() {
            c.set(Some((n + 1, bytes + size)));
        }
    });
}
unsafe impl GlobalAlloc for Counting {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        let p = unsafe { System.alloc(layout) };
        if !p.is_null() {
            count(layout.size());
        }
        p
    }
    unsafe fn realloc(&self, ptr: *mut u8, layout: Layout, size: usize) -> *mut u8 {
        let p = unsafe { System.realloc(ptr, layout, size) };
        if !p.is_null() {
            count(size);
        }
        p
    }
    unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
        unsafe { System.dealloc(ptr, layout) };
    }
}
#[global_allocator]
static GLOBAL: Counting = Counting;

type Validate = fn(&ContextPreparationInput, &ContextPreparationOutput) -> anyhow::Result<()>;

fn compare(input: &ContextPreparationInput, output: &ContextPreparationOutput) {
    let msg = |f: Validate| f(input, output).err().map(|e| e.to_string());
    assert_eq!(
        msg(baseline::validate_context_preparation_output),
        msg(candidate::validate_context_preparation_output)
    );
}

#[test]
fn unchanged_changed_and_malformed_diagnostic_parity() {
    let a = CanonicalMessage::text(MessageRole::User, "source A");
    let b = CanonicalMessage::text(MessageRole::Assistant, "source B");
    let mut same_part = a.clone();
    same_part.id = new_message_id();
    let mut bad_part = same_part.clone();
    bad_part.parts[0].payload = ContentPart::Text { text: "different content".into() };
    let mut bad_msg = b.clone();
    bad_msg.id = a.id;
    let has_same_part_changed_payload = vec![a.clone(), bad_part.clone()];
    let input = ContextPreparationInput::new(has_same_part_changed_payload.clone(), None);
    let output = ContextPreparationOutput::unchanged(has_same_part_changed_payload);
    assert!(candidate::validate_context_preparation_output(&input, &output).is_err());
    let members = [a, b, same_part, bad_part, bad_msg];
    let mut cases = 0;
    for n in 0..=3 {
        for mut sequence in 0..members.len().pow(n as u32) {
            let chosen = (0..n).map(|_| {
                let idx = sequence % members.len();
                sequence /= members.len();
                members[idx].clone()
            }).collect::<Vec<_>>();
            let input = ContextPreparationInput::new(chosen.clone(), None);
            let mut reverse = chosen.clone();
            reverse.reverse();
            for output in [
                ContextPreparationOutput::unchanged(chosen.clone()),
                ContextPreparationOutput::unchanged(reverse),
                ContextPreparationOutput::changed(chosen, None),
                ContextPreparationOutput::unchanged(Vec::new()),
            ] {
                compare(&input, &output);
                cases += 1;
            }
        }
    }
    assert_eq!(cases, 624);
    println!("diagnostic parity: {cases} cases");
}

fn measure(validator: Validate, input: &ContextPreparationInput, output: &ContextPreparationOutput)
    -> (usize, usize)
{
    MEASUREMENT.with(|c| c.set(Some((0, 0))));
    let result = black_box(validator)(black_box(input), black_box(output));
    let measured = MEASUREMENT.with(|c| c.take().unwrap());
    result.unwrap();
    measured
}

#[test]
fn unchanged_validation_makes_fewer_heap_requests() {
    for n in [5000, 50000] {
        let input = ContextPreparationInput::new(
            (0..n).map(|_| CanonicalMessage::text(MessageRole::User, "sample payload"))
                .collect(),
            None,
        );
        let output = ContextPreparationOutput::unchanged(input.messages.clone());
        for (before, after) in [
            (baseline::validate_context_preparation_output as Validate,
             candidate::validate_context_preparation_output as Validate)
        ] {
            let old = measure(before, &input, &output);
            let new = measure(after, &input, &output);
            assert!(new.0 < old.0 && new.1 < old.1);
            assert_eq!(old, measure(before, &input, &output));
            assert_eq!(new, measure(after, &input, &output));
            println!("{n} unchanged messages: heap requests {} -> {}; requested bytes {} -> {}",
                     old.0, new.0, old.1, new.1);
        }
    }
}
