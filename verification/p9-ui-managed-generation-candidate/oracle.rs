#![allow(dead_code, unused_imports, unused_mut)]
use std::{fs, io::{BufRead, BufReader, Read, Seek, SeekFrom, Write}, path::PathBuf, process::{Child, ChildStdout}};
use anyhow::{ensure, Result};
use serde_json::json;
mod packages;

mod preferences {pub fn config_dir() -> Option<std::path::PathBuf>{unreachable!("explicit synthetic roots only")}}
mod declarative {
    mod badge_place;
    mod icons {pub fn lucide(_: &str) -> Option<()>{unreachable!("no graphics")}}
    mod protocol;
    mod session { pub enum Update{State{}, Other} }
    pub mod managed_generation_candidate;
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


use declarative::managed_generation_candidate as generation;
fn fixture(dir:&std::path::Path, title:&str)->Result<packages::Contents>{
    fs::create_dir_all(dir)?;
    fs::copy(std::env::current_exe()?,dir.join("run"))?;
    fs::write(dir.join("payload"),title)?;
    fs::write(dir.join("extension.json"),serde_json::to_vec(&json!({
        "id":"demo","title":title,"protocol":4,"command":["./run","--probe"],"dependencies":{"core":false},
        "required_features":["manifest.dependencies.core.v1"],"surfaces":{"page":{}}
    }))?)?;
    packages::Contents::folder(dir)
}
// Native launcher takes the immutable captured dir; unchanged stock scanner otherwise keeps the alias.
fn captured(a:&generation::Selected)->Result<declarative::manifest::Installed>{
    let (mut installed,bad)=declarative::manifest::discover(a.physical().parent().unwrap());
    ensure!(bad.is_empty()&&installed.len()==1 && installed[0].dir==a.physical());
    let current=installed.remove(0);
    ensure!(current.manifest==generation::load(a)?);
    Ok(current)
}

fn race_child(root:PathBuf, name:&str)->Result<()>{
    let ext=root.join("extensions");
    let a=generation::select(&ext,"demo")?.unwrap();
    let files=fixture(&root.join(name),name)?;
    println!("ready"); std::io::stdout().flush()?;
    let mut go=String::new(); std::io::stdin().read_line(&mut go)?;
    ensure!(go=="go\n");
    match generation::publish(&ext,"demo",&files,Some(&a)){
        Ok(_) => println!("won"),
        Err(e) if e.to_string().contains("stale package selection") => println!("stale"),
        Err(e)=>return Err(e),
    }
    Ok(())
}

fn main()->Result<()>{
    use std::process::{Command,Stdio};
    let mut args=std::env::args().skip(1);
    let first=args.next().unwrap();
    if first=="--probe"{return probe();}
    if first=="--race"{return race_child(args.next().unwrap().into(),&args.next().unwrap());}
    let root=PathBuf::from(first);ensure!(root.is_absolute() && root.is_dir() && fs::read_dir(&root)?.next().is_none());
    let ext=root.join("extensions");
    let bundled=root.join("bundled"); let bundled_demo=bundled.join("demo"); let _=fixture(&bundled_demo,"shipped")?;
    ensure!(generation::resolve(&bundled,&ext,"demo")?.unwrap().1.dir==bundled_demo);
    let a=generation::publish(&ext,"demo",&fixture(&root.join("source-a"),"A")?,None)?;
    let (oa,ca)=generation::resolve(&bundled,&ext,"demo")?.unwrap();
    ensure!(oa==a.logical() && ca==captured(&a)?); let mut running_a=Probe::start(&ca)?; running_a.check("A/A")?;
    let b_files=fixture(&root.join("source-b"),"B")?;
    let b=generation::publish(&ext,"demo",&b_files,Some(&a))?;
    let (ob,cb)=generation::resolve(&bundled,&ext,"demo")?.unwrap();
    ensure!(ob==b.logical() && cb==captured(&b)?); let mut running_b=Probe::start(&cb)?; running_b.check("B/B")?;
    ensure!(a.logical()==b.logical() && a.physical()!=b.physical());
    running_a.check("A/A")?;
    let mut late=Probe::start(&ca)?;late.check("A/A")?;late.finish()?;
    ensure!(generation::publish(&ext,"demo",&b_files,Some(&a)).is_err());
    ensure!(generation::withdraw(&ext,"demo",&a).is_err() && generation::select(&ext,"demo")?==Some(b.clone()));
    let (stock,problems)=declarative::manifest::discover(&ext); ensure!(problems.is_empty()&&stock.len()==1);
    ensure!(stock[0].manifest.title=="B" && stock[0].dir==a.logical()); // explicit gate; default runtime still not pinned
    generation::restore(&ext,"demo",&b,&a)?;
    ensure!(generation::select(&ext,"demo")?==Some(a.clone()));running_b.check("B/B")?;
    let mut race=Vec::new();
    for name in ["race-C","race-D"]{
        let mut c=Command::new(std::env::current_exe()?).arg("--race").arg(&root).arg(name)
            .stdin(Stdio::piped()).stdout(Stdio::piped()).spawn()?;
        let mut out=BufReader::new(c.stdout.take().unwrap());
        let mut line=String::new();out.read_line(&mut line)?;ensure!(line=="ready\n");race.push((c,out));
    }
    for(c,_)in &mut race{c.stdin.as_mut().unwrap().write_all(b"go\n")?;}
    let mut outcomes=vec![];
    for (mut c,mut out) in race{ let mut l=String::new();out.read_line(&mut l)?;ensure!(c.wait()?.success());outcomes.push(l);}
    outcomes.sort();ensure!(outcomes==["stale\n","won\n"]);
    let last=generation::select(&ext,"demo")?.unwrap();
    ensure!(generation::restore(&ext,"demo",&b,&a).is_err());
    generation::withdraw(&ext,"demo",&last)?;
    ensure!(generation::select(&ext,"demo")?.is_none()&&declarative::manifest::discover(&ext).0.is_empty());
    running_a.check("A/A")?;running_b.check("B/B")?;
    running_a.finish()?;running_b.finish()?;
    ensure!(generation::resolve(&bundled,&ext,"demo")?.unwrap().1.dir==bundled_demo);
    let legacy=ext.join("demo");fs::create_dir(&legacy)?;fs::write(legacy.join("keep"),"legacy")?;
    ensure!(generation::publish(&ext,"demo",&b_files,None).is_err() &&fs::read_to_string(legacy.join("keep"))?=="legacy");
    fs::remove_dir_all(&legacy)?;
    std::os::unix::fs::symlink(format!(".proteus-ui-generation-{}/demo",uuid::Uuid::new_v4()),&legacy)?;
    ensure!(generation::select(&ext,"demo").is_err() && generation::resolve(&bundled,&ext,"demo").is_err());
    println!("{}",json!({"scope":"opt-in candidate, exact Desktop install_checked, load, discovery of physical generation, native launcher prefix, candidate pointer + synthetic local children","direct_catalog_integration":false,"default_scanner_returns_logical_alias":true,"active_a_after_upgrade":"A/A","late_a_after_upgrade":"A/A","active_b_after_rollback_and_withdraw":"B/B","two_writer_processes_same_expected":["stale","won"],"stale_rollback":"rejected","legacy_replacement":"refused","broken_active":"error","withdraw_restores_bundled":true,"broken_user_shadows_healthy_bundled":true,"reclamation":false}));
    Ok(())
}
