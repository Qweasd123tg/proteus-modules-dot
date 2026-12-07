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

struct Probe(Child,BufReader<ChildStdout>);
impl Probe {
    fn start(installed: &declarative::manifest::Installed) -> Result<Self> {
        let mut child = declarative::launch::spawn(installed)?;
        let out = child.stdout.take().expect("piped fixture output");
        Ok(Self(child, BufReader::new(out)))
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
        ensure!(self.0.wait()?.success()); Ok(())
    }
}
impl Drop for Probe { fn drop(&mut self){let _=self.0.kill();let _=self.0.wait();} }

fn main() -> Result<()> {
    let mut args=std::env::args_os().skip(1);
    let first=args.next().expect("usage: <empty-temp-dir> catalog|standalone");
    if first=="--probe" { return probe(); }
    let root=PathBuf::from(first);
    let method=args.next().expect("specify uninstall path");
    ensure!(root.is_absolute() && root.is_dir() && fs::read_dir(&root)?.next().is_none());
    let src=root.join("source"); let pkg=src.join("demo"); let ext=root.join("extensions");
    fs::create_dir_all(&pkg)?;
    fs::copy(std::env::current_exe()?,pkg.join("run"))?; // only this benign witness, no borrowed package executables
    let loc=catalog::Locations{extensions:ext.clone(),cache:root.join("cache"),plugins:root.join("plugins"),skills:root.join("skills"),modules:root.join("modules")};
    let source=catalog::Source{url:"fixture".into(),branch:None};
    let install=|v:&str,previous:Option<&catalog::Installed>| -> Result<catalog::Installed>{
        fs::write(pkg.join("extension.json"),serde_json::to_vec(&json!({
            "id":"demo","title":v,"protocol":4,"command":["./run","--probe"],"dependencies":{"core":false},
            "required_features":["manifest.dependencies.core.v1"],"surfaces":{"page":{}}
        }))?)?;
        fs::write(pkg.join("payload"),v)?;
        let e:catalog::schema::Entry=serde_json::from_value(json!({"id":"demo","kind":"client_extension","title":"Demo","category":"ui","version":v,"path":"demo"}))?;
        let cat=catalog::schema::Catalog{root:src.clone(),revision:None,title:"Fixture".into(),categories:vec![],entries:vec![e.clone()],problems:vec![]};
        catalog::install::prepare(&loc,&source,&cat,&e,previous,&root.join("unused-profile"),&[])
    };
    let discover=||->Result<declarative::manifest::Installed>{
        let (mut found, problems) = declarative::manifest::discover(&ext);
        ensure!(problems.is_empty() && found.len()==1);
        Ok(found.remove(0))
    };
    let a = install("A", None)?;
    let captured = discover()?; ensure!(captured.manifest.title=="A");
    let mut active_a = Probe::start(&captured)?;
    active_a.check("A/A")?;
    let b=install("B",Some(&a))?;
    let current=discover()?;ensure!(current.manifest.title=="B" && current.dir==captured.dir);
    ensure!(fs::read_dir(&ext)?.count()==1);
    active_a.check("not_found/A")?;
    let held=std::fs::read_to_string(captured.dir.join("payload"))?;
    ensure!(held=="B"); // captured Installed is an old manifest with a re-used path, not a pin
    let mut stale_spawn=Probe::start(&captured)?;
    stale_spawn.check("B/B")?; stale_spawn.finish()?;
    let mut active_b=Probe::start(&current)?; active_b.check("B/B")?;
    if method=="catalog" { catalog::install::remove_files(&loc,&b)?; }
    else {ensure!(method=="standalone"); declarative::package::remove(&ext,"demo")?;}
    ensure!(fs::read_dir(&ext)?.next().is_none());
    ensure!(declarative::manifest::discover(&ext).0.is_empty());
    active_b.check("not_found/B")?; active_a.check("not_found/A")?;
    active_a.finish()?; active_b.finish()?;
    println!("{}",json!({"schema":1,"uninstall":method.to_str(),"saved_A_registry_lookup_after_upgrade":"B",
       "old_A_child_lazy_after_upgrade":"not_found","old_A_child_open_fd_after_upgrade":"A",
       "late_launch_with_saved_A_metadata_reads":"B","B_child_lazy_after_uninstall":"not_found",
       "B_child_open_fd_after_uninstall":"B","worker_launch_prefix":"exact f6edc, synthetic probe transport"}));
    Ok(())
}
