#![allow(dead_code, unused_imports, unused_mut)]
mod packages; mod catalog;
mod preferences {pub fn config_dir() -> Option<std::path::PathBuf>{unreachable!("explicit synthetic roots only")}}
mod declarative {
    mod badge_place;
    mod icons {pub fn lucide(_: &str)->Option<()>{unreachable!("no graphics")}}
    mod protocol;
    mod session {pub enum Update{State{}, Other}}
    pub mod managed_ui_writer; pub mod managed_entry; pub mod package; pub mod manifest;
}
fn main()->anyhow::Result<()> {
   let args: Vec<_> = std::env::args_os().skip(1).collect();
   if args[0]=="legacy-remove" {return declarative::package::remove(std::path::Path::new(&args[1]),args[2].to_str().unwrap());}
   if args[0]=="legacy-install" {return declarative::package::install(std::path::Path::new(&args[1]),std::path::Path::new(&args[2]),&[]).map(drop);}
   let result=declarative::managed_entry::run(args)?;
   println!("{}",result.display()); Ok(())
}
