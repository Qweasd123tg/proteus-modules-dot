use proteus_contracts::{
    contracts::{HookEvent, HookResponse, apply_hook_response},
    domain::{ToolCall, ToolContent, ToolResult},
};
use serde::Deserialize;
use serde_json::json;

#[derive(Debug, Deserialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
struct Aggregate {
    count: i64,
    sum: i64,
    min: i64,
    max: i64,
}

#[derive(Debug, PartialEq, Eq)]
enum Rejected {
    OuterFailure,
    WrongCall,
    ToolDenied,
    WrongPayload,
    TooLarge,
    BadShape,
    BadBounds,
}

// Closed aggregate/v1 adapter: caller already owns the submitted batch and call id.
// This is a proof adapter, not code in the production Core.
fn accept(
    joined: Result<ToolResult, ()>,
    call: &ToolCall,
    count: i64,
) -> Result<Aggregate, Rejected> {
    let mut result = joined.map_err(|_| Rejected::OuterFailure)?;
    if result.call_id != call.id {
        return Err(Rejected::WrongCall);
    }
    if !result.ok || result.error.is_some() {
        return Err(Rejected::ToolDenied);
    }
    let [ToolContent::Json { value }] = &mut result.content[..] else {
        return Err(Rejected::WrongPayload);
    };
    // For this one tiny schema inspect only the immediate shape; reject any
    // nested or string fields before deserializing and without copying them.
    let Some(object) = value.as_object() else {
        return Err(Rejected::BadShape);
    };
    if object.len() > 4 {
        return Err(Rejected::TooLarge);
    }
    if !object.values().all(|val| val.as_i64().is_some()) {
        return Err(Rejected::BadShape);
    }
    let output: Aggregate = serde_json::from_value(value.take()).map_err(|_| Rejected::BadShape)?;
    if !(1..=64).contains(&count)
        || count != output.count
        || !(-1_000_000..=1_000_000).contains(&output.min)
        || !(-1_000_000..=1_000_000).contains(&output.max)
        || output.min > output.max
        || if count == 1 {
            output.min != output.max || output.sum != output.min
        } else {
            let fixed = output.min + output.max;
            let remaining = count - 2;
            !(fixed + remaining * output.min..=fixed + remaining * output.max).contains(&output.sum)
        }
    {
        return Err(Rejected::BadBounds);
    }
    Ok(output)
}

fn call() -> ToolCall {
    ToolCall::new("exec-1", "aggregate-v1", json!({"values":[2,3,-4,10]}))
}
fn candidate() -> ToolResult {
    let mut result = ToolResult::ok("exec-1".into(), "original display");
    result.content = vec![ToolContent::Json {
        value: json!({"count":4,"sum":11,"min":-4,"max":10}),
    }];
    result
}

#[test]
fn actual_display_hook_cannot_change_the_typed_candidate() {
    let call = call();
    let event = HookEvent::AfterTool {
        call: call.clone(),
        result: candidate(),
    };
    let updated = apply_hook_response(
        &event,
        &HookResponse::ToolOutput {
            output: r#"{"count":4,"sum":99,"min":-4,"max":10}"#.into(),
        },
    )
    .unwrap();
    let HookEvent::AfterTool { result, .. } = updated else {
        panic!("wrong event")
    };
    assert!(result.output.contains("99"));
    assert_eq!(
        accept(Ok(result), &call, 4),
        Ok(Aggregate {
            count: 4,
            sum: 11,
            min: -4,
            max: 10
        })
    );
}

#[test]
fn display_only_and_ambiguous_content_are_not_typed() {
    let call = call();
    let mut result = candidate();
    result.output = r#"{"count":4,"sum":11,"min":-4,"max":10}"#.into();
    result.content.clear();
    assert_eq!(accept(Ok(result), &call, 4), Err(Rejected::WrongPayload));
    let mut result = candidate();
    result.content.push(result.content[0].clone());
    assert_eq!(accept(Ok(result), &call, 4), Err(Rejected::WrongPayload));
}

#[test]
fn denied_and_wrong_call_are_not_successes() {
    let call = call();
    let mut denied = ToolResult::error("exec-1".into(), "not allowed");
    denied.content = candidate().content;
    assert_eq!(accept(Ok(denied), &call, 4), Err(Rejected::ToolDenied));
    let mut wrong = candidate();
    wrong.call_id = "other".into();
    assert_eq!(accept(Ok(wrong), &call, 4), Err(Rejected::WrongCall));
}

#[test]
fn malformed_and_out_of_contract_values_are_rejected() {
    let call = call();
    for (value, expected) in [
        (
            json!({"count":4,"sum":11,"min":-4,"extra":10}),
            Rejected::BadShape,
        ),
        (
            json!({"count":4,"sum":[11],"min":-4,"max":10}),
            Rejected::BadShape,
        ),
        (
            json!({"count":4,"sum":11,"min":-4,"max":10,"extra":1}),
            Rejected::TooLarge,
        ),
        (
            json!({"count":5,"sum":11,"min":-4,"max":10}),
            Rejected::BadBounds,
        ),
        (
            json!({"count":4,"sum":99,"min":-4,"max":10}),
            Rejected::BadBounds,
        ),
    ] {
        let mut result = candidate();
        result.content = vec![ToolContent::Json { value }];
        assert_eq!(accept(Ok(result), &call, 4), Err(expected));
    }
}

#[test]
fn invalid_hook_response_and_outer_err_do_not_settle_success() {
    let call = call();
    let raw = candidate();
    let event = HookEvent::AfterTool {
        call: call.clone(),
        result: raw.clone(),
    };
    let invalid = apply_hook_response(&event, &HookResponse::ToolArguments { args: json!({}) });
    assert!(invalid.is_err());
    assert!(raw.ok); // a raw success may exist independently of the joined error
    assert_eq!(
        accept(invalid.map(|_| raw).map_err(|_| ()), &call, 4),
        Err(Rejected::OuterFailure)
    );
}
