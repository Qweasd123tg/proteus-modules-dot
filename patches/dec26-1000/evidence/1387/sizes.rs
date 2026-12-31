use proteus_contracts::app_protocol::config_builder::{ConfigBuilderModule,ConfigBuilderSnapshot};
use proteus_contracts::domain::{ConfigField,ConfigValueSchema,ModuleConfigSchema};
const MODEL_SLOT:&str="model";
fn snapshot(n:usize,fields:usize,duplicate:bool)->ConfigBuilderSnapshot {
    let mut s=ConfigBuilderSnapshot::default();
    s.model_modules=(0..n).map(|i| {
        let id=if duplicate && i>0 && i%17==0 {i-1} else {i};
        ConfigBuilderModule{
            id:format!("openai-compatible-provider-profile-{id:05}"),
            slot:MODEL_SLOT.into(),
            description:Some(format!("Профиль модели номер {id}")),
            config_schema:(i%11!=0).then(||ModuleConfigSchema{
                fields:(0..fields).map(|f|ConfigField::new(
                    &format!("field_{i}_{f}"),
                    if f%3==0 {"Таймаут"} else {"Продвинутый параметр"},
                    "Сетевой параметр подключения провайдера и обращения к сервису",
                    ConfigValueSchema::text()
                )).collect()
            }),
            ..Default::default()
        }
    }).collect();
    s
}

fn main() {
 for n in [4,16,63,64,65,256,1024,4096] {
  for fields in [0,4] {
   let s=snapshot(n,fields,true);
   let bytes=serde_json::to_vec(&s).unwrap();
   let round:ConfigBuilderSnapshot=serde_json::from_slice(&bytes).unwrap();
   assert_eq!(round.model_modules.len(),n);
   println!("{n},{fields},{}",bytes.len());
  }
 }
}
