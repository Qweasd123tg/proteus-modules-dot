pub(crate) use proteus_contracts::{contracts,domain};
mod tool_diagnostics;
mod digest_hex;
mod core;
mod process_adapters;
mod app_server;
#[cfg(not(test))]
mod cases;
#[cfg(not(test))]
fn main() {
    let home=std::env::var_os("XDG_CACHE_HOME").unwrap();
    let dir=std::path::PathBuf::from(home);
    assert!(dir.is_absolute() && dir.ends_with("arch55-cache") && dir.parent().unwrap()==std::env::current_dir().unwrap());
    std::fs::create_dir(&dir).unwrap();
    tokio::runtime::Builder::new_current_thread().enable_time().build().unwrap().block_on(cases::run());
}
