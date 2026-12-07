#![allow(dead_code)]
mod declarative {
    pub mod manifest {
        use std::path::PathBuf;
        pub struct Manifest { pub command: Vec<String> }
        pub struct Installed { pub dir: PathBuf, pub manifest: Manifest }
        impl Installed {
            pub fn id(&self) -> &str { "fixture" }
        }
    }
    mod protocol {
        // Irrelevant to this fixture: no message is sent and stdout is empty.
        // A surprise decode must fail instead of silently passing the harness.
        #[derive(Debug)]
        pub struct Incoming;
        #[derive(serde::Serialize)]
        pub struct Outgoing<'a>(pub &'a str);
        pub fn parse(_: &str) -> anyhow::Result<Incoming> {
            panic!("fixture sent unexpected protocol bytes")
        }
    }
    pub mod process;
}

use anyhow::{Result,ensure};
use std::{env,fs,io,path::Path,thread,time::{Duration,Instant}};
const GENERATION:&str=".proteus-ui-generation-55555555-5555-4555-8555-555555555555";
fn wait_for(f:impl Fn()->bool, what:&str)->Result<()> {
    let end=Instant::now()+Duration::from_secs(6);
    while !f() {
        ensure!(Instant::now()<end,"timeout: {what}");
        thread::sleep(Duration::from_millis(5));
    }
    Ok(())
}

fn main()->Result<()> {
    let args:Vec<String>=env::args().collect();
    let root=Path::new(&args[2]);
    match args[1].as_str() {
        "leaf" => {
            // A closed test process ignores TERM only so the reaper state can
            // be observed. Existing source then sends KILL and calls wait().
            unsafe { libc::signal(libc::SIGTERM,libc::SIG_IGN); }
            ensure!(fs::read("payload.txt")?==b"version A\n");
            fs::write(root.join("entered"),[])?;
            thread::sleep(Duration::from_secs(8));
            Err(io::Error::other("actual Process reaper did not stop fixture").into())
        }
        "owner" => {
            let dir=root.join(GENERATION).join("fixture");
            let manifest=declarative::manifest::Manifest {command:vec![
                env::current_exe()?.to_str().unwrap().into(),"leaf".into(),args[2].clone(),
            ]};
            let (proc,signals)=declarative::process::Process::spawn(&declarative::manifest::Installed{dir,manifest})?;
            wait_for(||root.join("drop-process").is_file(),"ask to release process")?;
            drop(proc);
            drop(signals);
            fs::write(root.join("handles-dropped"),[])?;
            wait_for(||fs::read_dir(root.join(GENERATION)).unwrap().flatten().all(|e|
                !e.file_name().to_string_lossy().starts_with(".launch-")),"reaper cleans intent")?;
            fs::write(root.join("reaped"),[])?;
            Ok(())
        }
        _=>Err(io::Error::other("unknown fixture command").into())
    }
}
