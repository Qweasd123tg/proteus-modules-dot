mod model {
    include!(env!("ARCH_MODEL"));
}
use model::{CurrentTool, CurrentTurn};
use proteus_extension::{Value, json};
use std::mem::size_of;

fn check(owner: &CurrentTool, rows: &[Value], running: bool, index: usize, summary: &str) {
    let turn = owner.find(rows, running);
    assert_eq!(turn.summary().as_deref(), Some(summary));
    let plan = turn.snapshot().expect("summary and popup must have the same source");
    let text = rows[index]["tool"]["args"]["plan"][0]["step"].as_str().unwrap();
    assert_eq!(plan.steps[0].text, text);
    assert_eq!(plan.steps[0].text.as_ptr(), text.as_ptr());
    assert_eq!(plan.summary(), summary);
}

fn main() {
    let accepted=json!({"role":"assistant","tool":{
        "name":"update_plan","status":"done",
        "args":{"plan":[{"step":"accepted 🧪","status":"pending"}]}
    }});
    let draft=json!({"role":"assistant","tool":{
        "name":"update_plan","status":"running",
        "args":{"plan":[{"step":"draft λ","status":"completed"},
                         {"step":"other","status":"pending"}]}
    }});
    for badge_first in [false,true] {
        let rows=[json!({"role":"user"}),accepted.clone(),draft.clone()];
        let owner=CurrentTool::default();
        if badge_first {
            check(&owner,&rows,true,2,"План 1/2");
            check(&owner,&rows,false,1,"План 0/1");
        } else {
            assert_eq!(owner.find(&rows,false).snapshot().unwrap().steps[0].text,"accepted 🧪");
            assert_eq!(owner.find(&rows,true).snapshot().unwrap().steps[0].text,"draft λ");
            check(&owner,&rows,false,1,"План 0/1");
            check(&owner,&rows,true,2,"План 1/2");
        }
        for running in [true,false] {
            // A stale cached position remains a safe miss; never index blindly.
            assert!(owner.find(&rows[..1],running).summary().is_none());
            assert!(owner.find(&rows[..1],running).snapshot().is_none());
        }
    }
    println!("projection_size={} borrowed_and_guarded=true",size_of::<CurrentTurn<'_, '_>>());
}
