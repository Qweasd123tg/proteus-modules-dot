#![allow(dead_code)]
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use std::{
    cell::Cell,
    io::{self, Write},
};

include!("permission.rs");
mod model {
    include!("model.rs");
}
use model::{ModelRef, ReasoningConfig};
include!("model-option.rs");
mod selection {
    use super::ModelOption;
    include!("selection-summary.rs");
}
use selection::SelectionSummary;
mod settings;
use settings::{SessionSetting, SessionSettingChoice, SessionSettingControl};

mod projection {
    use super::*;
    include!("default.rsi");
    include!("display.rs");
    include!("owned-excerpt.rs");
    #[cfg(test)]
    include!("permission-test.rs");

    pub(super) fn consumed(
        mode: PermissionMode,
        active: &Option<ModelRef>,
        reasoning: &ReasoningConfig,
        selection: SelectionSummary,
    ) -> Vec<SessionSetting> {
        owned_render(mode,active,reasoning,selection)
    }

    pub(super) fn instrumented(mode: PermissionMode, count: &Cell<usize>, failed: bool) -> Vec<SessionSetting> {
        let options=(0..5).map(|i| {
            count.set(count.get()+1);
            choice(format!("k-{i}"), format!("N-{i}"), None)
        });
        render_selection(mode, None, None, options, &["cap".into()], failed)
    }
}
mod acp {
    use super::*;
    use agent_client_protocol::schema::v1::{
        SessionConfigOption,SessionConfigOptionCategory,SessionConfigSelectOption,
    };
    include!("acp.rs");
    pub(super) fn wire(settings: Vec<SessionSetting>) -> Vec<u8> {
        serde_json::to_vec(&render(settings)).unwrap()
    }
}

const MODES:[PermissionMode;4] = [PermissionMode::Plan,PermissionMode::Normal,PermissionMode::FullAccess,PermissionMode::Auto];
fn mode_text(mode: PermissionMode)->&'static str {
    match mode {
        PermissionMode::Plan => "plan",
        PermissionMode::Normal => "normal",
        PermissionMode::FullAccess => "full_access",
        PermissionMode::Auto => "auto",
    }
}
const LABELS:[(&str,&str,&str);4] = [
    ("plan","Только чтение","Доступны только инструменты, объявленные как чтение. Остальные вызовы запрещены."),
    ("normal","С подтверждением","Подтверждения и запреты определяются правилами выбранного профиля."),
    ("full_access","Полный доступ","Вызовы не требуют подтверждения. Явные запреты правил и ограничения среды сохраняются."),
    ("auto","Автоматически (прежний режим)","Разрешены инструменты чтения и записи; команды, сеть и опасные инструменты запрещены."),
];
fn value(name:&str, label:&str, description:Option<&str>)->Value {
    json!({"value":name, "name":label, "description":description})
}
fn selector(id:&str, name:&str, category:&str, current:&str, options:Vec<Value>)->Value {
    json!({"id":id,"name":name,"category":category,"control":{
        "type":"select","value":current,"options":options,
    }})
}
fn expected(
    mode:PermissionMode,
    active:&Option<ModelRef>,
    effort:Option<&str>,
    summary:&SelectionSummary,
)->Vec<Value> {
    let mut items=vec![selector(
        "mode","Permissions","mode",mode_text(mode),
        LABELS[..if matches!(mode,PermissionMode::Auto){4}else{3}].iter()
            .map(|(name,label,description)| value(name,label,Some(description))).collect(),
    )];
    if summary.error.is_some() {
        return items;
    }
    let active=active.as_ref().map(|m| m.model.as_str());
    let selectable=summary.models.iter().filter_map(|m| {
        if m.hidden && active!=Some(m.name.as_str()) {
            None
        } else {
            Some(value(&m.name,&m.label,m.description.as_deref()))
        }
    }).collect::<Vec<_>>();
    if !selectable.is_empty() {
        items.push(selector("model","Model","model",active.unwrap_or_default(),selectable));
    }
    if !summary.efforts.is_empty() {
        let mut efforts=vec![value("_default","Default",Some("Let the provider choose the reasoning effort"))];
        for effort in &summary.efforts {
            efforts.push(value(&format!("effort:{effort}"),effort,None));
        }
        let current=effort.map_or_else(||"_default".to_owned(),|effort|format!("effort:{effort}"));
        items.push(selector("reasoning_effort","Reasoning","thought_level",&current,efforts));
    }
    items
}
fn expected_acp(settings:&[Value])->Vec<Value> {
    settings.iter().map(|setting| {
        let options=setting["control"]["options"].as_array().unwrap().iter().map(|value|{
            let mut clone=value.clone();
            if clone["description"].is_null() {
                clone.as_object_mut().unwrap().remove("description");
            }
            clone
        }).collect::<Vec<_>>();
        json!({"id":setting["id"],"name":setting["name"],"category":setting["category"],
              "type":"select","currentValue":setting["control"]["value"],"options":options})
    }).collect()
}
fn fixture(shape:usize, hidden: usize, efforts: usize, failed:bool)->SelectionSummary {
    let names=["normal","hidden"," / ","Ω 🦀","normal","", "m\n v"];
    let mut models=Vec::new();
    for i in 0..shape {
        models.push(ModelOption {
            provider:["route-1","route-2","другой"][i%3].into(),
            name:names[i%names.len()].into(),
            label:format!("Model {i}: {}",names[i%names.len()]),
            description:(shape%2!=i%2).then(|| format!("note {i}→ ({shape})")),
            hidden:match hidden {0=>false,1=>true,2=>i%2==0,_=>i%3==0},
            ..Default::default()
        });
    }
    let effort_labels=["high","_default","lōw","", "high","none"];
    SelectionSummary {
        models,
        efforts:effort_labels[..efforts].iter().map(|s|s.to_string()).collect(),
        error:failed.then(|| "captured catalog fault".into()),
    }
}
fn write_frame(seq:&mut impl Write, bytes:&[u8]) {
    seq.write_all(&(bytes.len() as u64).to_le_bytes()).unwrap();
    seq.write_all(bytes).unwrap();
}
fn cap(settings:&[SessionSetting])->usize {
    let SessionSettingControl::Select { options,.. }=&settings[0].control else {
        panic!("first selector is permissions");
    };
    options.capacity()
}
fn main() {
    let stdout=io::stdout();
    let mut writer=stdout.lock();
    let mut cases=0;
    let mut checks=0;
    let mut failed_cases=0;
    let mut caps=[0;4];
    for (index,mode) in MODES.into_iter().enumerate() {
        for shape in 0..11 {
            for hidden in 0..4 {
                for efforts in [0,1,3,6] {
                    for active in [None,Some(""),Some("normal"),Some("hidden"),Some("Ω 🦀"),Some("unknown")] {
                        let active=active.map(|actual| ModelRef::new("route-1",actual));
                        let effort_index = (shape + hidden + efforts + active.as_ref().map_or(0,|model|model.model.chars().count())) % 5;
                        let wanted = [None,Some("high"),Some("_default"),Some("😀"),Some("none")][effort_index];
                        let reasoning=ReasoningConfig::new(wanted.map(str::to_owned),false);
                        for fail in [false,true] {
                            let inputs=fixture(shape,hidden,efforts,fail);
                            let oracle=expected(mode,&active,wanted,&inputs);
                            let borrowed=projection::render(mode,&active,&reasoning,&inputs);
                            let owned=projection::consumed(mode,&active,&reasoning,inputs);
                            assert_eq!(borrowed,owned,"owned and borrowed selector");
                            let wire=serde_json::to_vec(&borrowed).unwrap();
                            assert_eq!(serde_json::from_slice::<Vec<Value>>(&wire).unwrap(),oracle,"presentation oracle mode {mode:?} shape {shape} fail {fail}");
                            assert_eq!(serde_json::from_slice::<Vec<SessionSetting>>(&wire).unwrap(),borrowed);
                            let acp=acp::wire(owned);
                            assert_eq!(serde_json::from_slice::<Vec<Value>>(&acp).unwrap(),expected_acp(&oracle),"ACP oracle");
                            write_frame(&mut writer,&wire);
                            write_frame(&mut writer,&acp);
                            caps[index]=cap(&borrowed);
                            cases+=1;
                            failed_cases+=usize::from(fail);
                        }
                    }
                }
            }
        }
        for failed in [false,true] {
            let visits=Cell::new(0);
            let result=projection::instrumented(mode,&visits,failed);
            assert_eq!(visits.get(),if failed {0} else {5},"model adapter laziness");
            assert_eq!(result.len(),if failed {1} else {3});
            write_frame(&mut writer,&serde_json::to_vec(&(visits.get(),result)).unwrap());
            checks+=1;
        }
    }
    eprintln!("matrix={cases} failed_catalogues={failed_cases} iterator_consume_checks={checks} permission_vec_capacities={caps:?}");
}
