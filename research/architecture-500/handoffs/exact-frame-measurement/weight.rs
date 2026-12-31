fn visit_weight(v: &Value, charge: &mut impl FnMut(usize) -> bool) -> bool {
    if !charge(32) {
        return false;
    }
    match v {
        Value::String(s) => charge(s.len()),
        Value::Array(a) => a.iter().all(|v| visit_weight(v, charge)),
        Value::Object(o) => o
            .iter()
            .all(|(k, v)| charge(96 + k.len()) && visit_weight(v, charge)),
        _ => true,
    }
}

fn weight(v: &Value) -> usize {
    let mut total = 0;
    visit_weight(v, &mut |size| {
        total += size;
        true
    });
    total
}

fn weight_below(v: &Value, cap: usize) -> bool {
    let mut remaining = cap;
    visit_weight(v, &mut |size| {
        if size >= remaining {
            return false;
        }
        remaining -= size;
        true
    })
}

