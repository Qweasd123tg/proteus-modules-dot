#![allow(dead_code,unused_imports)]
pub(crate) use proteus_contracts::{contracts,domain};
static RELEASES: std::sync::atomic::AtomicUsize=std::sync::atomic::AtomicUsize::new(0);
static ABORTS: std::sync::atomic::AtomicUsize=std::sync::atomic::AtomicUsize::new(0);
mod agent_control {
    mod history; mod model_options; mod collaboration;
    const COLLABORATION_SOURCE: &str = "agent-control-collaboration";
    fn retain_summary(text: String, max_bytes: usize) -> String {
        if text.capacity() <= max_bytes { return text; }
        text[..text.floor_char_boundary(max_bytes)].to_owned()
    }
    pub async fn run(){ collaboration::run().await; }
}
fn main(){tokio::runtime::Builder::new_current_thread().enable_time().build().unwrap().block_on(agent_control::run())}
