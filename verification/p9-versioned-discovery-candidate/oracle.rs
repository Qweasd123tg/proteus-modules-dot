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
    pub mod publisher_fixture;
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



use declarative::{manifest, publisher_fixture as publisher};
use std::{os::unix::fs::symlink, path::Path};

fn fixture(dir: &Path, title: &str) -> Result<packages::Contents> {
    fs::create_dir_all(dir)?;
    fs::copy(std::env::current_exe()?,dir.join("run"))?;
    fs::write(dir.join("payload"), title)?;
    fs::write(dir.join("extension.json"), serde_json::to_vec(&json!({
        "id":"demo","title":title,"protocol":4,"command":["./run","--probe"],
        "dependencies":{"core":false},"required_features":["manifest.dependencies.core.v1"],
        "surfaces":{"page":{}}
    }))?)?;
    packages::Contents::folder(dir)
}

fn only(bundled:&Path, user:&Path, runtime_dir:&Path, logical:&Path, title:&str)->Result<manifest::Installed>{
    let (mut loaded,errors)=manifest::discover_sources(bundled,Some(user));
    let (presence,problems)=manifest::discover_presence(bundled,Some(user));
    ensure!(loaded.len()==1 && presence.len()==1 && errors.is_empty() && problems.is_empty(),
        "one healthy extension expected: count={}, errors={errors:?}",loaded.len());
    let found=loaded.remove(0);
    ensure!(found.manifest.title==title && found.dir==runtime_dir && presence[0].dir==logical);
    ensure!(found.user_folder(user).as_deref()==(logical.parent()==Some(user)).then_some(logical));
    Ok(found)
}

fn broken(bundled:&Path,user:&Path,logical:&Path)->Result<()>{
    let (loaded,errors)=manifest::discover_sources(bundled,Some(user));
    let (presence,problems)=manifest::discover_presence(bundled,Some(user));
    ensure!(loaded.is_empty() && presence.is_empty() && errors.len()==1 && errors==problems);
    ensure!(errors[0].dir==logical);
    Ok(())
}

fn main()->Result<()>{
    let first=std::env::args_os().nth(1).unwrap();
    if first=="--probe" { return probe(); }
    let root=PathBuf::from(first);
    ensure!(root.is_absolute() && root.is_dir() && fs::read_dir(&root)?.next().is_none());
    let bundled=root.join("bundled");let user=root.join("user");let logical=user.join("demo");
    let shipped=bundled.join("demo");let _=fixture(&shipped,"shipped")?;
    only(&bundled,&user,&shipped,&shipped,"shipped")?;

    let a=publisher::publish(&user,"demo",&fixture(&root.join("A"),"A")?,None)?;
    let captured=only(&bundled,&user,a.physical(),&logical,"A")?;
    let mut running_a=Probe::start(&captured)?; running_a.check("A/A")?;
    let b=publisher::publish(&user,"demo",&fixture(&root.join("B"),"B")?,Some(&a))?;
    let current=only(&bundled,&user,b.physical(),&logical,"B")?;
    let mut running_b=Probe::start(&current)?; running_b.check("B/B")?;
    running_a.check("A/A")?;
    let mut late=Probe::start(&captured)?; late.check("A/A")?; late.finish()?;
    publisher::withdraw(&user,"demo",&b)?;
    only(&bundled,&user,&shipped,&shipped,"shipped")?;
    running_a.check("A/A")?; running_b.check("B/B")?;
    running_a.finish()?;running_b.finish()?;

    // Reserved namespace rejects invalid, missing, cross-id, absolute and dot-spelled targets.
    let parent=b.physical().parent().unwrap().file_name().unwrap().to_str().unwrap();
    let bad=[".proteus-ui-generation-invalid/demo".to_owned(),
        format!(".proteus-ui-generation-{}/demo",uuid::Uuid::new_v4()),
        format!("{parent}/foo"),format!("{parent}/./demo"),format!("{parent}//demo"),format!("{parent}/demo/"),
        b.physical().display().to_string()];
    for target in &bad {
        symlink(target,&logical)?; broken(&bundled,&user,&logical)?; fs::remove_file(&logical)?;
    }
    let fake=format!(".proteus-ui-generation-{}",uuid::Uuid::new_v4());
    symlink(b.physical().parent().unwrap(),user.join(&fake))?;
    symlink(format!("{fake}/demo"),&logical)?; broken(&bundled,&user,&logical)?; fs::remove_file(&logical)?;
    let fake2=format!(".proteus-ui-generation-{}",uuid::Uuid::new_v4());
    fs::create_dir(user.join(&fake2))?;
    symlink(b.physical(),user.join(&fake2).join("demo"))?;
    symlink(format!("{fake2}/demo"),&logical)?; broken(&bundled,&user,&logical)?; fs::remove_file(&logical)?;
    // The reader can identify the managed pointer by known id even without the
    // permission to enumerate the user's directory (executed as an ordinary uid).
    use std::os::unix::fs::PermissionsExt;
    symlink(".proteus-ui-generation-invalid/demo",&logical)?;
    let saved = fs::metadata(&user)?.permissions();
    fs::set_permissions(&user,fs::Permissions::from_mode(0o300))?;
    let no_list = fs::read_dir(&user).is_err();
    let denied=if no_list { broken(&bundled,&user,&logical) } else { Ok(()) };
    fs::set_permissions(&user,saved)?;
    fs::remove_file(&logical)?;
    denied?;
    // Genuine legacy folders and links remain logical; bad user manifest still shadows bundled.
    let _=fixture(&logical,"legacy direct")?;
    only(&bundled,&user,&logical,&logical,"legacy direct")?;
    fs::write(logical.join("extension.json"),"not json")?;broken(&bundled,&user,&logical)?;
    let distinct=root.join("outside");fs::rename(&logical,&distinct)?;
    let _=fixture(&distinct,"legacy symlink")?;
    symlink(&distinct,&logical)?;only(&bundled,&user,&logical,&logical,"legacy symlink")?;
    fs::remove_file(&logical)?;
    symlink(root.join("absent"),&logical)?;only(&bundled,&user,&shipped,&shipped,"shipped")?;
    fs::remove_file(&logical)?;
    fs::write(&logical,"legacy file")?;
    let (found,problems)=manifest::discover_sources(&bundled,Some(&user));
    ensure!(found.is_empty() && problems.is_empty());
    println!("{}",json!({"base":"f6edc7231940092f83b4f99b05ed24acb20cf3d2","common_runtime_and_inventory_scan":true,
        "runtime_A_after_publish_B":"A/A","late_A_after_publish_B":"A/A","runtime_B_after_withdrawal":"B/B",
        "inventory_logical_path":true,"folder_user_logical_path":true,"withdrawal_reveals_bundled":true,
        "malformed_pointer_cases_rejected":bad.len()+2,"malformed_shadows_bundled":true,
        "non_listable_searchable_managed_shadow_test_ran":no_list,"legacy_direct_symlink_dangling_file_and_bad_manifest":5,"modified_desktop_writer":false,"gpui":false}));
    Ok(())
}
