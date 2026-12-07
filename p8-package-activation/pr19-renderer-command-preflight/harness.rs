mod packages;
mod declarative {
    mod manifest {
        use anyhow::{Result, ensure};
        use std::path::Path;
        // This oracle deliberately delegates only parsing the command field;
        // the full app manifest and ZIP codec are outside this isolated check.
        #[derive(serde::Deserialize)]
        pub struct Manifest { pub command: Vec<String> }
        pub fn load(dir: &Path) -> Result<Manifest> {
            let value: Manifest = serde_json::from_slice(&std::fs::read(dir.join("extension.json"))?)?;
            ensure!(!value.command.is_empty());
            Ok(value)
        }
    }
    pub mod package {
        use anyhow::{Result, ensure};
        use std::{ffi::CString, os::unix::ffi::OsStrExt as _, path::{Component,Path}};
        include!("validate_staged.rs");
    }
}
use std::{fs,os::unix::fs::PermissionsExt,path::Path};
use packages::Contents;
use declarative::package::validate_staged;
fn folder(p:&Path, command:&str, asset:&str, mode:Option<u32>) {
    fs::create_dir_all(p.join("bin")).unwrap();
    fs::write(p.join("extension.json"), serde_json::to_vec(&serde_json::json!({"command":[command, "./argument-not-a-worker"]})).unwrap()).unwrap();
    fs::write(p.join("asset.txt"), asset).unwrap();
    if let Some(mode)=mode {
        let file=p.join("bin/worker");
        fs::write(&file, "test bytes, never executed").unwrap();
        fs::set_permissions(&file, fs::Permissions::from_mode(mode)).unwrap();
    }
}
#[test]
fn failed_late_package_staging_keeps_old_bytes() {
    let tmp=tempfile::tempdir().unwrap();
    let root=tmp.path().join("install");
    let a=tmp.path().join("A");
    folder(&a,"./bin/worker","old asset",Some(0o755));
    let installed=Contents::folder(&a).unwrap().install_checked(&root,"fixture",false,validate_staged).unwrap();
    let original=fs::read(installed.join("extension.json")).unwrap();
    for (i,mode) in [None,Some(0o644)].into_iter().enumerate() {
        let b=tmp.path().join(format!("B{i}"));
        folder(&b,"bin/worker","new asset",mode);
        let failure=Contents::folder(&b).unwrap().install_checked(&root,"fixture",true,validate_staged).unwrap_err();
        assert!(failure.to_string().contains(if mode.is_some(){"не исполняемый"}else{"отсутствует"}));
        assert_eq!(fs::read(installed.join("extension.json")).unwrap(), original);
        assert_eq!(fs::read(installed.join("asset.txt")).unwrap(), b"old asset");
        assert_ne!(fs::metadata(installed.join("bin/worker")).unwrap().permissions().mode() & 0o111,0);
        assert_eq!(fs::read_dir(&root).unwrap().count(),1);
    }
    let c=tmp.path().join("C");
    folder(&c,"bin/worker","valid asset",Some(0o755));
    Contents::folder(&c).unwrap().install_checked(&root,"fixture",true,validate_staged).unwrap();
    assert_eq!(fs::read(installed.join("asset.txt")).unwrap(),b"valid asset");
}
#[test]
fn external_commands_keep_runtime_resolution() {
    let tmp=tempfile::tempdir().unwrap();
    for cmd in ["bare-cmd", "/outside/worker", "../outside/worker"] {
        folder(tmp.path(),cmd,"data",None);
        validate_staged(tmp.path()).unwrap();
    }
}
