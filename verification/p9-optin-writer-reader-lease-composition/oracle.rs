#![allow(dead_code, unused_imports, unused_mut)]
use std::{fs, io::{BufRead, BufReader, Read, Seek, SeekFrom, Write}, path::PathBuf, process::{Child, ChildStdout}};
use anyhow::{ensure, Result};
use serde_json::json;
mod packages;
mod catalog;

mod preferences {pub fn config_dir() -> Option<std::path::PathBuf>{unreachable!("explicit synthetic roots only")}}
mod declarative {
    mod badge_place;
    mod icons {pub fn lucide(_: &str) -> Option<()>{unreachable!("no graphics")}}
    mod protocol;
    mod session { pub enum Update{State{}, Other} }
    pub mod managed_ui_writer;
    mod launch_lease;
    pub struct Pin(launch_lease::LaunchLease);
    impl Pin {
        pub fn acquire(entry:&manifest::Installed)->anyhow::Result<Option<Self>> {
            Ok(launch_lease::LaunchLease::acquire(&entry.dir,entry.id())?.map(Self))
        }
        pub fn confirmed_gone(self){self.0.confirmed_gone();}
    }
    pub mod package;
    pub mod manifest;
    pub mod launch;
}

fn probe() -> Result<()> {
    let mut descriptor = fs::File::open("payload")?;
    for line in std::io::stdin().lock().lines() {
        match line?.as_str() {
            "probe" => {
                let lazy = match fs::read_to_string("payload") {
                    Ok(data) => data,
                    Err(e) if e.kind() == std::io::ErrorKind::NotFound => "not_found".into(),
                    Err(e) => return Err(e.into()),
                };
                let mut held = String::new();
                descriptor.seek(SeekFrom::Start(0))?;
                descriptor.read_to_string(&mut held)?;
                println!("{lazy}/{held}");
                std::io::stdout().flush()?;
            }
            "quit" => break,
            _ => anyhow::bail!("unexpected fixture command")
        }
    }
    Ok(())
}

struct Probe(Child,BufReader<ChildStdout>,Option<declarative::Pin>);
impl Probe {
    fn start(installed: &declarative::manifest::Installed) -> Result<Self> {
        let pin=declarative::Pin::acquire(installed)?;
        let mut child = match declarative::launch::spawn(installed){
            Ok(c)=>c, Err(e)=>{if let Some(pin)=pin{pin.confirmed_gone();}return Err(e);}
        };
        let out = child.stdout.take().expect("piped fixture output");
        Ok(Self(child, BufReader::new(out),pin))
    }
    fn check(&mut self, expected:&str) -> Result<()> {
        self.0.stdin.as_mut().expect("piped fixture input").write_all(b"probe\n")?;
        let mut line=String::new();
        ensure!(self.1.read_line(&mut line)? != 0 && line.trim_end()==expected,
                "actual {:?}; expected {expected:?}",line);
        Ok(())
    }
    fn finish(&mut self)->Result<()> {
        self.0.stdin.take().expect("piped fixture input").write_all(b"quit\n")?;
        ensure!(self.0.wait()?.success());
        if let Some(pin)=self.2.take(){pin.confirmed_gone();}
        Ok(())
    }
}
impl Drop for Probe { fn drop(&mut self){let _=self.0.kill();if self.0.wait().is_ok(){if let Some(pin)=self.2.take(){pin.confirmed_gone();}}} }




use declarative::{manifest,managed_ui_writer::Writer,package};
use std::path::Path;
use std::os::unix::fs::PermissionsExt;

fn fixture(dir:&Path,title:&str,id:&str,broken:bool)->Result<packages::Contents>{
    fs::create_dir_all(dir)?;
    fs::copy(std::env::current_exe()?,dir.join("run"))?;
    fs::write(dir.join("payload"),title)?;
    fs::write(dir.join(".lease"),"archive member, not host lease")?;
    let mut m=json!({"id":id,"title":title,"protocol":4,"command":["./run","--probe"],
        "dependencies":{"core":false},"required_features":["manifest.dependencies.core.v1"],"surfaces":{"page":{}}});
    if broken {
        m["required_features"]=json!(["manifest.dependencies.core.v1","manifest.agent_instructions.v1"]);
        m["agent_instructions"]=json!([{"skill":"missing","path":"skills/missing"}]);
    }
    fs::write(dir.join("extension.json"),serde_json::to_vec(&m)?)?;
    packages::Contents::folder(dir)
}

fn discover(root:&Path,title:&str)->Result<manifest::Installed>{
    let (mut found,problems)=manifest::discover_sources(&root.join("never-bundled"),Some(root));
    ensure!(problems.is_empty() && found.len()==1);
    let found=found.remove(0);ensure!(found.manifest.title==title);
    let lease=found.dir.parent().unwrap().join(".lease");
    let meta=lease.symlink_metadata()?;
    ensure!(meta.file_type().is_file() && meta.len()==0 && meta.permissions().mode()&0o777==0o600);
    ensure!(fs::read_to_string(found.dir.join(".lease"))?=="archive member, not host lease");
    Ok(found)
}
fn held(entry:&manifest::Installed,expect:bool)->Result<()>{
    let generation=entry.dir.parent().unwrap();
    let file=fs::OpenOptions::new().read(true).write(true).open(generation.join(".lease"))?;
    match file.try_lock(){
        Err(std::fs::TryLockError::WouldBlock)=>ensure!(expect),
        Ok(())=>ensure!(!expect),
        Err(std::fs::TryLockError::Error(e))=>return Err(e.into()),
    }
    let intents=fs::read_dir(generation)?.filter_map(|e|e.ok()).filter(|e|e.file_name().as_encoded_bytes().starts_with(b".launch-")).count();
    ensure!(intents==usize::from(expect));
    Ok(())
}
fn version_count(root:&Path)->Result<usize>{
    Ok(fs::read_dir(root)?.filter_map(|e|e.ok()).filter(|e|e.file_name().as_encoded_bytes().starts_with(b".proteus-ui-generation-")).count())
}

fn main()->Result<()>{
    use catalog::{Installed, Locations, Source, Target};
    let first=std::env::args_os().nth(1).unwrap();
    if first=="--probe"{return probe();}
    let root=PathBuf::from(first);
    ensure!(root.is_absolute() && root.is_dir() && fs::read_dir(&root)?.next().is_none());
    let writer=Writer::new_isolated(&root)?;
    let loc=Locations{extensions:writer.root().to_owned(),cache:root.join("cache"),plugins:root.join("plugins"),skills:root.join("skills"),modules:root.join("modules")};
    let id="demo";let logical=writer.root().join(id);
    let source=Source{url:"fixture".into(),branch:None};
    let no_profile=root.join("unused");
    let none=writer.capture(id)?;
    package::install_managed_contents(&none,fixture(&root.join("A"),"A",id,false)?,&[])?;
    let a=discover(writer.root(),"A")?;
    let mut live_a=Probe::start(&a)?;live_a.check("A/A")?;
    ensure!(version_count(writer.root())?==1);
    let expect_a=writer.capture(id)?;
    ensure!(package::install_managed_contents(&expect_a,fixture(&root.join("bad-contents"),"Bad",id,true)?,&[]).is_err());
    ensure!(package::install_managed_contents(&expect_a,fixture(&root.join("wrong-id"),"Bad","other",false)?,&[]).is_err());
    ensure!(version_count(writer.root())?==1 && discover(writer.root(),"A")?.dir==a.dir);
    let catalog_dir=root.join("source-catalog");let _=fixture(&catalog_dir.join(id),"B",id,false)?;
    let entry:catalog::schema::Entry=serde_json::from_value(json!({"id":id,"kind":"client_extension","title":"Demo","category":"ui","version":"B","path":id}))?;
    let cat=catalog::schema::Catalog{root:catalog_dir,revision:None,title:"Fixture".into(),categories:vec![],entries:vec![entry.clone()],problems:vec![]};
    let prior=Installed{source:source.clone(),entry:id.into(),version:"A".into(),kind:entry.kind,profile:None,target:Target::Folder{path:logical.clone()}};
    let prior=catalog::install::ManagedReceipt::adopt_selected(prior,&expect_a)?;
    let b=catalog::install::prepare_managed(&loc,&source,&cat,&entry,Some(&prior),&no_profile,&[id.into()],&expect_a)?;
    ensure!(matches!(&b.receipt.target,Target::Folder {path} if *path==logical));
    live_a.check("A/A")?;
    ensure!(package::remove_managed(&expect_a).is_err());
    ensure!(package::install_managed_contents(&expect_a,fixture(&root.join("stale"),"Stale",id,false)?,&[]).is_err());
    ensure!(version_count(writer.root())?==2);
    let installed_b=discover(writer.root(),"B")?;
    let mut live_b=Probe::start(&installed_b)?;live_b.check("B/B")?;
    let expect_b=writer.capture(id)?;
    package::install_managed_contents(&expect_b,fixture(&root.join("C"),"C",id,false)?,&[])?;
    let c=discover(writer.root(),"C")?;
    let mut live_c=Probe::start(&c)?;live_c.check("C/C")?;
    ensure!(catalog::install::remove_managed(&loc,&b,&expect_b).is_err());
    ensure!(catalog::install::prepare_managed(&loc,&source,&cat,&entry,Some(&b),&no_profile,&[id.into()],&expect_b).is_err());
    let expect_c=writer.capture(id)?;
    ensure!(catalog::install::remove_managed(&loc,&b,&expect_c).is_err());
    ensure!(catalog::install::prepare_managed(&loc,&source,&cat,&entry,Some(&b),&no_profile,&[id.into()],&expect_c).is_err());
    ensure!(discover(writer.root(),"C")?.dir==c.dir);
    package::remove_managed(&expect_c)?;
    let (found,problems)=manifest::discover_sources(&root.join("never-bundled"),Some(writer.root()));
    ensure!(found.is_empty() && problems.is_empty() && version_count(writer.root())?==3);
    live_a.check("A/A")?;live_b.check("B/B")?;live_c.check("C/C")?;
    for package in [&a,&installed_b,&c]{held(package,true)?;}
    live_a.finish()?;live_b.finish()?;live_c.finish()?;
    for package in [&a,&installed_b,&c]{held(package,false)?;}
    let mut late_a=Probe::start(&a)?;held(&a,true)?;late_a.check("A/A")?; late_a.finish()?;held(&a,false)?;
    let vacant=writer.capture(id)?;
    let current=catalog::install::prepare_managed(&loc,&source,&cat,&entry,None,&no_profile,&[],&vacant)?;
    let latest=discover(writer.root(),"B")?;
    catalog::install::remove_managed(&loc,&current,&writer.capture(id)?)?;
    ensure!(latest.dir.is_dir() && !logical.exists() && version_count(writer.root())?==4);
    // Product's existing module entry still publishes a real directory in legacy mode.
    let ordinary=Locations{extensions:root.join("ordinary"),..loc};
    let old=catalog::install::prepare(&ordinary,&source,&cat,&entry,None,&no_profile,&[])?;
    let old_path=ordinary.extensions.join(id);
    ensure!(old_path.symlink_metadata()?.file_type().is_dir() && version_count(&ordinary.extensions)?==0);
    catalog::install::remove_files(&ordinary,&old)?;
    ensure!(!old_path.exists());
    println!("{}",json!({"sequence":"archive post-decode A → catalog B → archive post-decode C → archive withdrawal → catalog reinstall and withdrawal",
        "archive_decoder_ran":false,"catalog_managed_adapter_ran":true,"exact_process_launch_lease_helper":true,
        "held_after_withdrawal_before_wait":3,"released_with_intent_removed_after_wait":3,
        "late_A_reuses_physical_lease_after_withdrawal":true,"synthetic_process_A_B_C_after_withdrawal":["A/A","B/B","C/C"],
        "retained_published_generations":4,"sibling_lease_files":4,"wrong_catalog_receipt_with_fresh_snapshot_denied":true,"rejected_pre_publish_manifest_missing_skill":true,
        "rejected_wrong_id":true,"stale_archive_and_catalog_removals_rejected":true,"legacy_catalog_untouched":true,"gpui":false,"reclamation":false}));
    Ok(())
}
