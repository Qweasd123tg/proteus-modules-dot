// Compare only catalog parse, resolve and validation. No SDK, UI, or IPC timing.
use std::hint::black_box;
use std::time::Instant;
use serde_json::{Map, Value, json};

mod catalog;

fn payload(count: usize, named: bool) -> String {
    let mut entries = Map::new();
    let mut children = Vec::new();
    let examples = [
        ("text","Text", json!({"text":"marker αβ"})),
        ("metric","Metric", json!({"label":"Values","value":"12","tone":"default"})),
        ("table","Table", json!({"columns":["A","B"],"rows":[["1","2"]],"filterable":true})),
        ("bar_chart","BarChart", json!({"bars":[{"label":"Thursday","value":9,"tone":"#008811"}]})),
        ("svg","Svg", json!({"width":30,"height":40,"source":"<svg width='30' height='40'/>"})),
    ];
    let mut kinds = examples.iter().cycle();
    for i in 0..count {
        let (wire, alias, props) = kinds.next().unwrap();
        if named {
            let id=i.to_string();
            entries.insert(id.clone(),json!({"type":alias,"props":props}));
            children.push(Value::from(id));
        } else {
            let mut node=props.clone();
            node["type"]=Value::from(*wire);
            children.push(node);
        }
    }
    if named {
        entries.insert("root".into(),json!({"type":"Stack","children":children}));
        json!({"root":"root","elements":entries}).to_string()
    } else {
        json!({"type":"stack","children":children}).to_string()
    }
}

fn time_work(count: usize, named: bool) -> u128 {
    let input=payload(count,named);
    let before=catalog::render("json-render", &input, true).unwrap();
    assert_eq!(before["children"].as_array().unwrap().len(),count);
    let mut rounds = [0u128; 9];
    let reps=if count<200 {45} else {15};
    for item in &mut rounds {
        let step=Instant::now();
        for _ in 0..reps {
            black_box(catalog::render("json-render", black_box(&input), true).unwrap());
        }
        *item=step.elapsed().as_nanos()/reps;
    }
    rounds.sort_unstable();
    rounds[4]
}

fn main() {
    for named in [false,true] {
        for count in [32,128,1024,1800]{
            println!("{named} {count} {}",time_work(count, named));
        }
    }
}
