#![allow(dead_code, unused_imports)]
extern crate self as sha2;
mod catalog;
mod packages;

#[link(name = "crypto")]
unsafe extern "C" {
    fn SHA256(data: *const u8, length: usize, output: *mut u8) -> *mut u8;
}
pub struct Sha256(Vec<u8>);
pub struct Output([u8; 32]);
pub trait Digest {
    fn new() -> Self;
    fn update(&mut self, data: &[u8]);
    fn finalize(self) -> Output;
    fn digest(data: &[u8]) -> Output;
}
impl Digest for Sha256 {
    fn new() -> Self {
        Self(Vec::new())
    }
    fn update(&mut self, data: &[u8]) {
        self.0.extend_from_slice(data)
    }
    fn finalize(self) -> Output {
        Self::digest(&self.0)
    }
    fn digest(data: &[u8]) -> Output {
        let mut output = [0; 32];
        let result = unsafe { SHA256(data.as_ptr(), data.len(), output.as_mut_ptr()) };
        assert!(!result.is_null());
        Output(output)
    }
}
impl std::fmt::LowerHex for Output {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        for b in self.0 {
            write!(f, "{b:02x}")?;
        }
        Ok(())
    }
}

#[test]
fn known_sha256_control() {
    assert_eq!(
        format!("{:x}", Sha256::digest(b"abc")),
        "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    );
}

mod declarative {
    pub(crate) mod manifest {
        pub(crate) struct Manifest {
            pub(crate) id: String,
        }
        pub(crate) fn parse(_: &str) -> anyhow::Result<Manifest> {
            unreachable!("catalog template oracle does not parse Client Extensions")
        }
        pub(crate) fn load(_: &std::path::Path) -> anyhow::Result<Manifest> {
            unreachable!("catalog template oracle does not load Client Extensions")
        }
    }
}
fn main() -> anyhow::Result<()> {
 use std::path::PathBuf;
 let args: Vec<_> = std::env::args_os().skip(1).map(PathBuf::from).collect();
 anyhow::ensure!(args.len()==2 && args.iter().all(|p| p.is_absolute()), "want absolute fixture-checkout and profile paths");
 let root=PathBuf::from(std::env::var_os("XDG_DATA_HOME").unwrap()).join("catalog");
 let loc=catalog::Locations { modules:root.join("modules"),cache:root.join("cache"), extensions:root.join("extensions"), plugins:root.join("plugins"),skills:root.join("skills") };
 let entry:catalog::schema::Entry=serde_json::from_str(&std::fs::read_to_string(args[0].join("entry.json"))?)?;
 let cat=catalog::schema::Catalog { root:args[0].clone(),revision:None,title:"Local catalog".into(),categories:vec![],entries:vec![entry.clone()],problems:vec![] };
 let source=catalog::Source { url:"local-fixture".into(),branch:None };
 let installed=catalog::install::prepare(&loc,&source,&cat,&entry,None,&args[1],&[])?;
 println!("{}",serde_json::to_string(&installed)?); Ok(())
}
