use std::{path::{Path,PathBuf},time::Duration};
use anyhow::Result;
use proteus_module_protocol::{ProcessComponentBinding,ProcessExportBinding,v3::{ComponentBroker,ComponentBrokerOptions}};
use proteus_process_host::ProcessSpec;
use serde_json::json;
fn connect(binary:&Path, parent:&Path, db:&Path)->Result<ComponentBroker>{
    let binding=ProcessComponentBinding::new("fts-fixture",[ProcessExportBinding::new(
        "tool","sqlite_memory","v7",json!({"path":db}),
    )?])?;
    let spec=ProcessSpec::new(binary.to_str().expect("UTF-8 fixture path")).cwd(parent);
    ComponentBroker::connect(spec,binding,ComponentBrokerOptions{handshake_timeout:Duration::from_secs(1),
         ..ComponentBrokerOptions::default()})
}
fn main()->Result<()>{
    let a:Vec<_>=std::env::args_os().skip(1).map(PathBuf::from).collect();assert_eq!(a.len(),4);
    let parent=a[1].parent().unwrap();
    let expected="SQLite memory index incomplete; check an offline copy.";
    let mut good=0;
    for _ in 0..12 {
        let m=connect(&a[0],parent,&a[1])?;
        let manifest=m.manifest()?;
        assert_eq!(manifest.component_id,"fts-fixture");
        assert_eq!(manifest.exports.len(),1);
        assert_eq!(manifest.exports[0].module_id,"sqlite_memory");
        drop(m);
        let err=connect(&a[0],parent,&a[2]).expect_err("partial FTS must not reach ready");
        let rendered=format!("{err:#}");
        assert!(rendered.contains(expected),"{rendered}");
        good+=1;
    }
    let err=connect(&a[0],parent,&a[3]).expect_err("future format must not reach ready");
    assert!(!format!("{err:#}").contains(expected));
    println!("healthy manifests: 12; incomplete typed replies via patched native broker: {good}; unrelated denial remains generic: 1");
    Ok(())
}
