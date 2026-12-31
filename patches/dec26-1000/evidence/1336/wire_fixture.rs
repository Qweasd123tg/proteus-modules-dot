use uuid::Uuid;
#[derive(Clone)] pub struct SettingChoice {pub group:Option<String>, pub value:String, pub name:String, pub description:Option<String>}
#[derive(Clone)] pub struct Chat {pub id:String,pub title:String,pub workspace:String,pub project:Uuid,pub running:bool,pub pending:usize,pub updated_at_ms:u64}
#[derive(Clone,Default)] pub struct State {pub chat:String,pub title:String,pub run_id:Option<String>,pub requests:Vec<()>}
