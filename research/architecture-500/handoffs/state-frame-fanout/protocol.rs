use serde::Serialize;
#[derive(Clone, Debug, Serialize)]
#[serde(tag = "type", rename_all = "snake_case")]
pub enum Outgoing<'a> {
    SessionUpdate {
        context: &'a str,
        session_dir: &'a std::path::Path,
        update: super::session::WireUpdate<'a>,
    },
}
