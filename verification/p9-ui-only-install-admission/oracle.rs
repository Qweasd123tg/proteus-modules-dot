#![allow(dead_code,unused_imports)]
use std::{collections::BTreeMap, fs, path::{Path,PathBuf}};
use anyhow::{ensure,Result};
use serde_json::json;
mod packages;
mod catalog;
mod preferences { pub fn config_dir()->Option<std::path::PathBuf>{unreachable!("explicit synthetic roots only")} }
mod declarative { mod badge_place; mod protocol; pub mod manifest;
mod session {pub enum Update { State{}, Other }}
mod icons {pub fn lucide(_: &str)->Option<()> {unreachable!("no graphics in this check")}} }

fn snapshot(root:&Path)->Result<BTreeMap<PathBuf,Vec<u8>>> {
    fn visit(base:&Path, at:&Path, map:&mut BTreeMap<PathBuf,Vec<u8>>)->Result<()> {
        for ent in fs::read_dir(at)? { let ent=ent?; let path=ent.path();
            if ent.file_type()?.is_dir() {visit(base,&path,map)?;}
            else {ensure!(ent.file_type()?.is_file());map.insert(path.strip_prefix(base)?.to_owned(),fs::read(path)?);}
        } Ok(())
    }
    let mut map=BTreeMap::new();visit(root,root,&mut map)?;Ok(map)
}

fn main()->Result<()> {
    let root=std::env::args_os().nth(1).map(PathBuf::from).expect("supply a fresh absolute temp root");
    ensure!(root.is_absolute() && root.is_dir() && fs::read_dir(&root)?.next().is_none());
    let src=root.join("source");let pkg=src.join("demo");let ext=root.join("extensions");
    fs::create_dir_all(pkg.join("guide"))?;
    let loc=catalog::Locations{extensions:ext.clone(),cache:root.join("cache"),plugins:root.join("plugins"),skills:root.join("skills"),modules:root.join("modules")};
    let source=catalog::Source{url:"fixture".into(),branch:None};
    let entry=|v:&str| ->Result<catalog::schema::Entry> { Ok(serde_json::from_value(json!({
        "id":"demo","kind":"client_extension","title":"Demo","category":"ui","version":v,"path":"demo"
    }))?) };
    let install=|v:&str,previous:Option<&catalog::Installed>|->Result<catalog::Installed>{
        let e=entry(v)?; let cat=catalog::schema::Catalog{root:src.clone(),revision:None,title:"Fixture".into(),categories:vec![],entries:vec![e.clone()],problems:vec![]};
        catalog::install::prepare(&loc,&source,&cat,&e,previous,&root.join("unused-profile"),&[])
    };
    let manifest=|v:u32,label:&str|json!({
        "id":"demo","title":label,"protocol":v,"command":["not-started"],
        "dependencies":{"core":false},"required_features":["manifest.dependencies.core.v1","widgets.steps.state.v1","manifest.agent_instructions.v1"],
        "agent_instructions":[{"skill":"demo/guide","path":"guide"}],"surfaces":{"page":{}}
    });
    let put=|v,label|->Result<()> {fs::write(pkg.join("extension.json"),serde_json::to_vec(&manifest(v,label))?)?;Ok(())};
    put(4,"A")?; fs::write(pkg.join("guide/SKILL.md"),"A guide")?;
    fs::write(pkg.join("guide/marker.txt"),"A")?;
    let receipt=install("A",None)?;
    let live=ext.join("demo");
    ensure!(matches!(&receipt.target,catalog::Target::Folder{path} if *path==live));
    ensure!(receipt.profile.is_none() && receipt.version=="A");
    let v=declarative::manifest::load(&live)?;ensure!(!v.dependencies.core && v.surfaces.page.is_some() && v.title=="A");
    let a=snapshot(&live)?;ensure!(a.len()==3 && a==snapshot(&pkg)?);
    let intact=||->Result<()>{
        ensure!(snapshot(&live)?==a && declarative::manifest::load(&live)?.title=="A");
        let names=fs::read_dir(&ext)?.map(|e|e.map(|e|e.file_name())).collect::<std::io::Result<Vec<_>>>()?;
        ensure!(names==[std::ffi::OsString::from("demo")]);Ok(())
    };
    put(5,"bad-protocol")?;fs::write(pkg.join("guide/marker.txt"),"reject-me")?;
    let bad=format!("{:#}",install("B1",Some(&receipt)).unwrap_err());
    ensure!(bad.contains("unsupported extension protocol 5; expected 4"),"{bad}");intact()?;
    put(4,"missing-skill")?;fs::remove_file(pkg.join("guide/SKILL.md"))?;
    let bad=format!("{:#}",install("B2",Some(&receipt)).unwrap_err());
    ensure!(bad.contains("cannot resolve SKILL.md for demo/guide"),"{bad}");intact()?;
    put(4,"C")?;fs::write(pkg.join("guide/SKILL.md"),"C guide")?;fs::write(pkg.join("guide/marker.txt"),"C")?;
    let good=install("C",Some(&receipt))?;
    ensure!(good.version=="C" && good.profile.is_none() && matches!(&good.target,catalog::Target::Folder{path} if *path==live));
    ensure!(declarative::manifest::load(&live)?.title=="C" && snapshot(&live)?==snapshot(&pkg)? && snapshot(&live)?!=a);
    ensure!(!loc.skills.exists() && !loc.modules.exists() && !loc.plugins.exists());
    println!("{}",json!({"schema":1,"initial":"A","declared_core":false,"accepted_steps_feature":true,
        "protocol_5":"refused","protocol_4_missing_skill":"refused","old_files_compared_after_each_refusal":a.len(),
        "residual_staging_after_refusal":false,"valid_upgrade":"C","agent_skill_installed":false,"extension_launched":false}));
    Ok(())
}
