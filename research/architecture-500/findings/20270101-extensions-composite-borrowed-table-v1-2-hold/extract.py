#!/usr/bin/env python3
"""Reconstruct exact JSON report V1 source on immutable Ext checkout; no compiler."""
import hashlib,json,re,subprocess,sys
from pathlib import Path
PHASE=Path(__file__).resolve().parent
REPO=PHASE.parent/"ext-native-git-revision-v2-20270101/repo"
BASE="3c7dc2ac7e807c42d93db4c94d3239df0113e9bb"
TREE="229ba2e8221ec6d3e3bd3cd3d9a1bf01ef761840"
PATCH="cdd216a36ce2bc0bb871178d893751c037c3365c5eeae903756f03eaf1240213"
PREPOST={"packages/json-render/src/catalog.rs":{"pre":"9773c38c8aa0b9eb9cb8d93696c39183d1680a5d","post":"ee92acfeacad44c5a171dabf011ccb621f6761cd","pre_bytes":21784,"post_bytes":22158,"pre_sha256":"1b63e1c13f7fc3345c490175acb43f51b9316ee6d518986b8493afc9f1ade124","post_sha256":"952101175be7f5b6f5fc4f8c1356ef90f0c8aa73055d07647b2c29c16d8ba908"},"packages/json-render/src/catalog/composite.rs":{"pre":None,"post":"c709c68840ed978ff3c70864d1e827d71b15ee7f","pre_bytes":0,"post_bytes":13689,"pre_sha256":None,"post_sha256":"d4ac2978e88a9dea163498c6504c0c86da3b085328facf0e0f01a5047d6ad443"},"packages/json-render/src/inline_table.rs":{"pre":"3b29b22450f6cb114588c163fa98b41e275881b3","post":"22ec2c3781397c84f2786edca23e9ddd4811c8ca","pre_bytes":24197,"post_bytes":24039,"pre_sha256":"4b1ef7906d2d53bc376a94163b14ee7aa35efad00dd64d40fcac8440755d3ee1","post_sha256":"a7a5ed0a48c34170c01c8956ec3e5e57de8ae27f9d96723e85f4d8983b0a6bfe"},"packages/json-render/src/main.rs":{"pre":"1de6b6c5279d68c817551337ddce7cab38c53505","post":"ea7680cdec3aa1549de26a51c9e1c1348b7d2f93","pre_bytes":23669,"post_bytes":24174,"pre_sha256":"be45cb626337849993e7cdce34b3c244fc4072020999ab740cfcaaa73a4d44bf","post_sha256":"5f6c696b8f30300719435873d96d904757b08e5f1b8f189299a660b6aed6c573"},"packages/json-render/tests/process.rs":{"pre":"63a0ed5a9071bf1df98cb4678986ad785d62b167","post":"bd563b6a48cdb2a6df63e20d5c287d0db4bae37a","pre_bytes":5797,"post_bytes":7627,"pre_sha256":"4f3892bc75444d23b783061fe51ae325b6cebdd0f1ff7386a26ce6fd9c1acfdd","post_sha256":"fcb3fef2a19a4caf5444e4d9d3df34efe1ed3bced4ad070829ce40ab0de4ea7a"},"sdk/src/host.rs":{"pre":"77a62e0447eab960377ae8a49ebf7816e717e38a","post":"39c7cd867e7856a20b1612d3d05119f3901f53d8","pre_bytes":61030,"post_bytes":61043,"pre_sha256":"1c5d0dbefecaca004672566980aa0b413fc51323e29a41ce0d84ed674be7027f","post_sha256":"f5ae500c6b8c3fe371ca23c3a4fa44e2db0c0d89e53ba76ef3f5b52d651572d6"},"sdk/src/host/views.rs":{"pre":"214f22a465f40cfc94ec0fae497a1a795604735f","post":"0faf550b5434b4b475d1773273f8c5e00b1fa711","pre_bytes":30688,"post_bytes":31893,"pre_sha256":"ba5b7c89f2a3c7df07d6c84d5746a80bae1e4243018c7b3c2840bd9cfe53d47f","post_sha256":"f6f5ae357d6c9b43b09ab15eef4e458abe6e9e0e10ad932440f3919040ca83b1"},"sdk/src/lib.rs":{"pre":"3043ce9af154aa470b34a39f20625620a05007eb","post":"b55f8d06931e89c67a6c9c2b6eecfffd3c3578fb","pre_bytes":6607,"post_bytes":6620,"pre_sha256":"ae9b7a9f799649cc7d08401f26b232321e96024ffce8b99493077c8244fe2e06","post_sha256":"e7d25739571fa0324278f9c52053f2c9c9d65af921d72ade59bd310d6e26a01b"}}
COMMON={"packages/json-render/src/catalog/element_tree.rs":{"blob":"ba989f83d86acbe1a51d69c7c9b1dfa24d046ab2","sha256":"6ac997c08f80127361ab7bb074b2f065d43cc93fa47139a298b5576937f828b8","bytes":25402},"packages/json-render/src/catalog/svg_size.rs":{"blob":"f445c13775d5dca9683a97395ff44ef11da28433","sha256":"8d71c3425eae7da894349ec8652c3361c0a3db5f9bfa561394a9bdb475e7fd1c","bytes":15937},"support/encoded_byte_budget.rs":{"blob":"e40c4f960d7dcc379e3aa21a387d6d7af3491e43","sha256":"d925c8783eec28e224789913bfae416ae34aeaaf0b8babab65bb8a214d650447","bytes":1142},"sdk/Cargo.toml":{"blob":"f409caa073ab29a5d3f8bbb5c31abbd5ed716eb3","sha256":"6d68a1e12335234f06a39e12cf65c76a9dffbb929127785d6577a3006eaef534","bytes":655},"support/line-frame/Cargo.toml":{"blob":"6c4f12b37615a9a2ae1e0bbf2d17a2f4948a40ef","sha256":"aea3377b65491760482e80c6df7d28358c0dedeb540091d0b2332a45a1d2436b","bytes":166},"Cargo.toml":{"blob":"c89ab077a3ff541f18070f75d3000f5ea9020976","sha256":"8adc89b22377b4586c5876a03b390d01ec4f5b2c7cb3767529ca473d7622a5cb","bytes":484},"packages/json-render/Cargo.toml":{"blob":"46e7ce61644aeb981993ae09ab05c52eaa681752","sha256":"7743571ddb6ef490f2ef15eb9d89a26f9a6a97a44dd35fb41979bb8c5ccab4ab","bytes":494},"Cargo.lock":{"blob":"64f7fed7053255a4fd538aa2c77b3a72e40c664c","sha256":"7a7fb7240f089d6aa5f8567d2ee90829724d4e80bce0a9d73bae76bb76b9c39a","bytes":7778}}
def sha(raw):return hashlib.sha256(raw).hexdigest()
def blob(raw):return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
def verify_bytes(raw, expected, suffix=""):
 assert blob(raw)==expected.get("blob",expected.get(suffix))
 assert len(raw)==expected.get("bytes",expected.get(suffix+"_bytes"))
 assert sha(raw)==expected.get("sha256",expected.get(suffix+"_sha256"))
def check_repo():
 def git(*a):return subprocess.check_output(["git","-C",REPO,*a],text=True).strip()
 assert git("rev-parse","HEAD")==BASE and git("rev-parse","HEAD^{tree}")==TREE
 assert git("status","--porcelain")==""
def sources(patch):
 assert sha(patch)==PATCH
 result={};count=0
 for section in re.split(rb"(?m)^diff --git a/",patch)[1:]:
  ls=section.splitlines(keepends=True);path=ls[0].split(b" b/")[0].decode()
  assert path in PREPOST and path not in result
  rec=PREPOST[path]
  if rec["pre"] is None:
   assert not (REPO/path).exists();before=b""
  else:
   before=(REPO/path).read_bytes();verify_bytes(before,rec,"pre")
  hunks=[];i=0
  while i<len(ls):
   if not ls[i].startswith(b"@@ "):i+=1;continue
   m=re.match(rb"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@",ls[i]);assert m
   a=int(m[1]);an=int(m[2] or 1);b=int(m[3]);bn=int(m[4] or 1);i+=1;x=[];y=[]
   while i<len(ls) and not ls[i].startswith(b"@@ "):
    l=ls[i];i+=1;assert l[:1] in (b" ",b"-",b"+")
    if l[:1]!=b"+":x.append(l[1:])
    if l[:1]!=b"-":y.append(l[1:])
   assert len(x)==an and len(y)==bn;hunks.append((a,b,x,y));count+=1
  def apply(raw,reverse=False):
   lines=raw.splitlines(keepends=True);out=[];pos=0
   for a,b,x,y in hunks:
    if reverse:a,b,x,y=b,a,y,x
    start=a-1 if a else 0
    assert start>=pos and lines[start:start+len(x)]==x
    out.extend(lines[pos:start]);out.extend(y);pos=start+len(x)
   return b"".join(out+lines[pos:])
  after=apply(before);verify_bytes(after,rec,"post")
  assert apply(after,True)==before
  result[path]=(before.decode(),after.decode())
 assert set(result)==set(PREPOST) and count==12
 return result
def sec(s,a,b):
 assert s.count(a)==1,(a,s.count(a))
 i=s.index(a);return s[i:s.index(b,i)]
def replace_once(s,a,b):
 assert s.count(a)==1,(a,s.count(a))
 return s.replace(a,b,1)
def generate(patch):
 check_repo();p=sources(patch);up={}
 for path,rec in COMMON.items():
  raw=(REPO/path).read_bytes();verify_bytes(raw,rec);up[path]=raw.decode()
 out={"encoded_byte_budget.rs":up["support/encoded_byte_budget.rs"]}
 host=p["sdk/src/host.rs"]
 writer=[sec(s,"fn write_frame(","#[cfg(test)]\nmod frame_writer_tests") for s in host]
 assert writer[0]==writer[1]
 out["writer.rs"]="use serde::Serialize;\n"+writer[0]
 for i,name in enumerate(("old","new")):
  m=p["packages/json-render/src/main.rs"][i]
  base=sec(m,"//! The package interprets","impl Extension for Visualizations")
  base=replace_once(base,'#[path = "../../../support/encoded_byte_budget.rs"]\nmod encoded_byte_budget;','use crate::encoded_byte_budget;')
  sample=sec(m,"const SAMPLE: &str = ","\n#[cfg(test)]")
  views=p["sdk/src/host/views.rs"][i]
  wrapper_start="struct StringTable<'a>" if i==0 else "#[doc(hidden)]\npub struct StringTable<'a>"
  wrapper=sec(views,wrapper_start,"/// Render a code widget")
  # SDK views uses prelude std::result::Result; this extracted package module imports an anyhow alias.
  wrapper=replace_once(wrapper,"-> Result<S::Ok, S::Error>","-> std::result::Result<S::Ok, S::Error>")
  base+="\n"+sample+"\nuse serde::ser::{Serialize,SerializeMap};\nuse proteus_extension::TableField;\n"+wrapper
  # Keep exact real JSON branch and memo methods. Only publication is a
  # fixture mounted-Content sink: root and LF, not Host route/envelope/ACK.
  render=sec(m,'            "json-render" => {\n','            language => {')
  assert render.endswith("            }\n")
  render=render[len('            "json-render" => {\n'):-len("            }\n")]
  base+="""
struct MountedContent<'a,W> { out:&'a mut W, filters:bool }
impl<W:std::io::Write> MountedContent<'_,W> {
 fn has_feature(&self,feature:&str)->bool {
    debug_assert_eq!(feature,"widgets.table.filterable.v1");
    self.filters
 }
 fn show_content_table(&mut self,_view:&str,fields:&[TableField<'_>])->bool {
    crate::write_frame(&mut *self.out,&StringTable(fields));
    true
 }
 fn show_content_serialized(&mut self,_view:&str,root:&impl Serialize)->bool {
    crate::write_frame(&mut *self.out,root);
    true
 }
 fn show_transient_root(&mut self,_view:&str,root:Arc<Value>) {
    crate::write_frame(&mut *self.out,&*root);
 }
}
impl Visualizations {
 fn fixture_render<W:std::io::Write>(&mut self,view:&str,input:Arc<Content>,filters:bool,out:&mut W)->Result<()> {
    let source=&input.source;
    let mut host=MountedContent{out,filters};
"""+render+"""
    Ok(())
 }
}
#[derive(Default)]
pub struct State(Visualizations);
impl State {
 pub fn render<W:std::io::Write>(&mut self,view:&str,input:&Arc<Content>,filters:bool,out:&mut W)->Result<()> {
    self.0.fixture_render(view,Arc::clone(input),filters,out)
 }
 pub fn memo(&self)->bool { self.0.last_json.is_some() }
 pub fn close(&mut self,view:&str){self.0.release_json(view)}
}
pub fn direct(source:&str,filters:bool)->Result<bool>{
 if let Some(t)=inline_table::TableSource::large(source) {
  catalog::check_source(source)?;
  return Ok(t.project(filters)?.is_some())
 }
 Ok(false)
}
"""
  if i==1:
   base+="""
pub fn composite(source:&str,filters:bool)->bool{
 catalog::CompositeSource::large(source).and_then(|r|r.project(filters)).is_some()
}
"""
  out[name+".rs"]=base
  j="packages/json-render/src/"
  out[name+"/catalog.rs"]=p[j+"catalog.rs"][i]
  out[name+"/inline_table.rs"]=p[j+"inline_table.rs"][i]
  for file in ("element_tree.rs","svg_size.rs"):
   out[name+"/catalog/"+file]=up[j+"catalog/"+file]
  if i==1:
   # SDK baseline path crate provides identical TableField/TableText.
   # Only expose exact new StringTable tuple locally in this same-image fixture.
   out[name+"/catalog/composite.rs"]=replace_once(p[j+"catalog/composite.rs"][1],"use proteus_extension::{StringTable, TableField};","use super::super::StringTable;\nuse proteus_extension::TableField;")
 return out
def main():
 assert not sys.flags.optimize
 out=generate((PHASE/"candidate.patch").read_bytes())
 for name,source in out.items():
  raw=source.encode();path=PHASE/name
  if sys.argv[1:]==["--emit"]:
   path.parent.mkdir(parents=True,exist_ok=True)
   with path.open("xb") as f:f.write(raw)
  else:
   assert sys.argv[1:]==[] and path.is_file() and not path.is_symlink() and path.read_bytes()==raw,name
  print(name,len(raw),sha(raw))
if __name__=="__main__":main()
