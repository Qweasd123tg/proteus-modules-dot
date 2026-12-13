use std::path::PathBuf;
use crate::core::Runtime;

mod model_selection;
mod config_summary;
mod session_settings;
mod session_behavior {
    pub async fn setting(_: &super::AppServerHandle)->Option<proteus_contracts::app_protocol::settings::SessionSetting>{None}
}
mod session_selection { pub struct SelectionUpdate; }
#[cfg(test)]
mod acp {
    mod settings {
        use agent_client_protocol::schema::v1::*;
        use proteus_contracts::app_protocol::settings::{SessionSetting,SessionSettingControl};
        include!("acp/settings/project.rs");
        mod tests;
    }
}
pub(crate) struct AppServerHandle {
    pub runtime:Runtime,
    pub config_path:Option<PathBuf>,
    pub cwd:PathBuf,
}
impl AppServerHandle {
    async fn set_model_name(&self,_:String)->anyhow::Result<()> {panic!("outside projection")}
    async fn rearm_idle_worker_retirement(&self) {panic!("outside projection")}
    pub(crate) async fn resolve(&self,scope:&str)->(proteus_contracts::app_protocol::config::ConfigSummary,bool){
        use config_summary::CatalogScope::*;
        self.project_config_summary(match scope{"local"=>Local,"cached"=>Cached,"active"=>Active,"all"=>All,_=>panic!()}).await
    }
}
