#![allow(dead_code)]
pub use proteus_tabs as tabs;
pub const APP_ID: &str = "proteus-isolated-pilot-probe";
mod conversations {
    use std::path::PathBuf;
    use serde::{Serialize, Deserialize};
    #[derive(Clone, Copy, PartialEq, Eq)] pub enum AgentKind { Proteus, Codex }
    #[derive(Clone, Debug, Serialize, Deserialize)]
    #[serde(deny_unknown_fields)]
    pub(crate) struct SavedProteusSelection {
        pub(crate) workspace: PathBuf,
        pub(crate) session_dir: PathBuf,
        pub(crate) session_id: uuid::Uuid,
    }
    impl PartialEq for SavedProteusSelection {
        fn eq(&self,other:&Self)->bool {
            self.session_id==other.session_id
            && self.workspace.as_os_str()==other.workspace.as_os_str()
            && self.session_dir.as_os_str()==other.session_dir.as_os_str()
        }
    }
    impl Eq for SavedProteusSelection {}
}
mod preferences {
    use std::path::PathBuf;
    use serde::{Serialize, Deserialize};
    #[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
    #[serde(deny_unknown_fields)]
    pub struct TabWorkspace { pub workspace:PathBuf, pub profile:Option<String> }
    pub struct Preferences { pub tabs: crate::tabs::ChatSpaces, pub tabs_workspace:Option<TabWorkspace> }
    #[path="WRITER"] pub mod tab_stamps;
}
mod launch {
    use std::path::PathBuf;
    use crate::conversations::AgentKind;
    #[derive(Clone, PartialEq, Eq)] pub enum StartupIntent { Restore, Fresh }
    #[derive(Clone)] pub enum Target { Spawn { profile: Option<String> }, Attach { origin:String,token:String } }
    #[derive(Clone)] pub struct LaunchOptions {
        pub target:Target,pub agent:AgentKind,pub startup:StartupIntent,pub workspace:PathBuf,
    }
}
mod api {
    use crate::conversations::SavedProteusSelection;
    pub struct Api(pub bool, pub std::sync::Arc<std::sync::Mutex<Vec<SavedProteusSelection>>>);
    pub struct ExactResumeAck(SavedProteusSelection);
    impl Api {
        pub fn resume_exact(&self, s:&SavedProteusSelection)->anyhow::Result<ExactResumeAck>{
            self.1.lock().unwrap().push(s.clone());
            anyhow::ensure!(self.0,"mock rejection");
            Ok(ExactResumeAck(s.clone()))
        }
        pub fn connection_id(&self)->u64 { 12 }
    }
    impl ExactResumeAck {
        pub fn selection(&self)->&SavedProteusSelection { &self.0 }
        pub fn connection(&self)->u64 { 12 }
    }
}
mod connection { pub struct BackendGuard; }
mod ui {
    use crate::conversations::SavedProteusSelection;
    pub(crate) struct AdmittedCatalogSelection(pub SavedProteusSelection);
    impl AdmittedCatalogSelection {
        pub(crate) fn selection(&self) -> &SavedProteusSelection { &self.0 }
    }
    #[path="ADMITTED"] mod admitted;
}
