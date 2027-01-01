#!/usr/bin/env python3
"""Reconstruct exact retired GET V1 source slices; no compiler."""
import hashlib,json,re,subprocess,sys
from pathlib import Path
PHASE=Path(__file__).resolve().parent
REPO=PHASE.parent/"ext-native-git-revision-v2-20270101/repo"
BASE="3c7dc2ac7e807c42d93db4c94d3239df0113e9bb"
TREE="229ba2e8221ec6d3e3bd3cd3d9a1bf01ef761840"
PATCH="186d0fe2eb76175696541aa34cd0196b62e7d1087bc53de75238c55168966b9d"
PREPOST={"sdk/src/host/api.rs":{"pre":"b4af9ca923624f259f0b482754f2a6e8c09f29d0","post":"a030f4262dacb3009a3a65c8c6034493748a9b9e","pre_sha256":"186d1d657eff185ad879a82bd23cf40208f79c0816812c8f44148e2107cbfa19","post_sha256":"1b39260141c6270d0a446d8edc628e299e3c83c5a8088b95c90e403d8d175599","pre_bytes":20044,"post_bytes":20594},"sdk/src/host/background_http.rs":{"pre":"f26166d7f6cefc6067b831a05ff9c8b3fe5ccb3e","post":"67014d37ccf8bf9aeb32a9abbdee590f20a353a7","pre_sha256":"98cdfc97bbc3692e510cce7bbf22f434344d254a98f146f490ae34fff51f97a5","post_sha256":"3158a4cecb81a5c40ab481512101e78953b3c797ba4b7a1cbea9178726f6c27a","pre_bytes":57963,"post_bytes":70613}}
COMMON={"support/encoded_byte_budget.rs":{"blob":"e40c4f960d7dcc379e3aa21a387d6d7af3491e43","sha256":"d925c8783eec28e224789913bfae416ae34aeaaf0b8babab65bb8a214d650447","bytes":1142},"support/encoded_json_string.rs":{"blob":"0c3dfdeb9d39e91766fc42996f1ee8a0f8371d00","sha256":"e2f5c618f6f60d673302382015c660b449177f8e6e866d79164ba89c486b4398","bytes":980},"sdk/src/value.rs":{"blob":"fa42ca08e872f4609a2ee21113ce8f80cc8388c9","sha256":"5bd5e3c54b3419beb552ac1059f4aac357c772f514b3af5a8ffabf112f80ae3a","bytes":4621},"Cargo.lock":{"blob":"64f7fed7053255a4fd538aa2c77b3a72e40c664c","sha256":"7a7fb7240f089d6aa5f8567d2ee90829724d4e80bce0a9d73bae76bb76b9c39a","bytes":7778},"Cargo.toml":{"blob":"c89ab077a3ff541f18070f75d3000f5ea9020976","sha256":"8adc89b22377b4586c5876a03b390d01ec4f5b2c7cb3767529ca473d7622a5cb","bytes":484},"sdk/Cargo.toml":{"blob":"f409caa073ab29a5d3f8bbb5c31abbd5ed716eb3","sha256":"6d68a1e12335234f06a39e12cf65c76a9dffbb929127785d6577a3006eaef534","bytes":655},"support/line-frame/Cargo.toml":{"blob":"6c4f12b37615a9a2ae1e0bbf2d17a2f4948a40ef","sha256":"aea3377b65491760482e80c6df7d28358c0dedeb540091d0b2332a45a1d2436b","bytes":166},"sdk/src/host/http_worker.rs":{"blob":"f728a30490f0541c3a497a20d49dd649373d21aa","sha256":"32fbe7523b51440b0cc8a48771f33a374e3ac6c21e408775a7d35a6cd8f91dd5","bytes":1805},"sdk/src/host.rs":{"blob":"77a62e0447eab960377ae8a49ebf7816e717e38a","sha256":"1c5d0dbefecaca004672566980aa0b413fc51323e29a41ce0d84ed674be7027f","bytes":61030}}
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
 assert set(result)==set(PREPOST) and count==9
 return result
def sec(s,a,b):
 assert s.count(a)==1,(a,s.count(a))
 i=s.index(a);return s[i:s.index(b,i)]
def replace_once(s,a,b):
 assert s.count(a)==1,(a,s.count(a))
 return s.replace(a,b,1)
def generated_phase(method,older):
 body=sec(method,"            move || {\n","            }\n        })")
 body=body[len("            move || {\n"):]
 route="" if not older else "    let request=move || request().and_then(decode);\n"
 return """use anyhow::Result;
use serde_json::Value;
use std::sync::atomic::{AtomicBool,Ordering};
// Source-linked direct phase: the actual worker closure's body.
// Outside it, request and decoder adapters supply the completed body.
#[inline(never)]
pub fn phase(
    request:impl FnOnce()->Result<String>,
    decode:impl FnOnce(String)->Result<Value>,
    account:impl FnOnce(&Value)->Result<usize>,
    owner:&AtomicBool,
)->Result<(Value,usize)> {
"""+route+body+"}\n"
def generate(patch):
 check_repo();p=sources(patch);up={}
 for name,r in COMMON.items():
  raw=(REPO/name).read_bytes();verify_bytes(raw,r);up[name]=raw.decode()
 a=p["sdk/src/host/api.rs"];b=p["sdk/src/host/background_http.rs"]
 def decoder(s,old):return sec(s,"fn decode_json(" if old else "pub(super) fn decode_json(","fn request_url")
 d0=decoder(a[0],True);d1=decoder(a[1],False)
 assert "pub(super) "+d0==d1
 out={"encoded_byte_budget.rs":up["support/encoded_byte_budget.rs"],"encoded_json_string.rs":up["support/encoded_json_string.rs"],"http_worker.rs":up["sdk/src/host/http_worker.rs"],"decoder.rs":"use anyhow::Result;\nuse serde_json::Value;\n"+d1.replace("pub(super) fn","pub(crate) fn",1)}
 envelope=[sec(s,"const SNAPSHOT_SIZE_OVERFLOW:","impl ReadTransfer {") for s in b]
 account=[sec(s,"    fn response_bytes(","    fn start_read_accounted(") for s in b]
 assert envelope[0]==envelope[1] and account[0]==account[1]
 out["account.rs"]="use anyhow::Result;\nuse serde::Serialize;\nuse serde_json::{Map,Value};\nuse crate::{encoded_byte_budget::EncodedByteBudget,encoded_json_string};\n"+envelope[0]+account[0].replace("    fn response_bytes(","pub(crate) fn response_bytes(",1)
 methods=[sec(s,"    fn start_read_accounted(","\n}\n\n// A GET owns") for s in b]
 out["old.rs"]=generated_phase(methods[0],True);out["new.rs"]=generated_phase(methods[1],False)
 send=[sec(s,"    fn send_http(","\n}\n\n"+("fn decode_json(" if i==0 else "pub(super) fn decode_json(")) for i,s in enumerate(a)]
 assert send[0]==send[1]
 client=sec(a[0],"const DEFAULT_TIMEOUT:","impl Host {")
 host=up["sdk/src/host.rs"];value=up["sdk/src/value.rs"]
 out["transport.rs"]="use anyhow::Result;\nuse serde_json::Value;\nuse std::time::Duration;\n"+sec(host,"/// HTTP status with the server","#[cfg(feature = \"http-api\")]")+sec(host,"/// Адрес и токен HTTP API","/// Typed original source")+sec(value,"static NULL:","// Retained widgets")+client+"\nstruct Sender;\nimpl Sender {\n"+send[0]+"\n}\n"+sec(a[0],"fn request_url<","#[cfg(test)]")+"""
pub(crate) fn agent()->ureq::Agent{Client::default().agent}
pub(crate) fn url(origin:&str,path:&str,query:&[(&str,&str)],session:Option<&str>)->String{
 request_url(origin,path,query.iter().copied(),session)
}
pub(crate) fn send(agent:&ureq::Agent,server:&Server,url:&str)->Result<String>{
 Sender::send_http(agent,server,url,None,None,false)
}
"""
 # Shared exact worker and retirement source. Only old/new method names
 # differ so both variants can coexist in one native fixture image.
 fragments=[
 ("struct Transfer<T> {","#[derive(Debug)]\npub struct HttpPending"),
 ("#[derive(Hash, Eq, PartialEq)]\nstruct ReadKey","impl ReadKey {"),
 ("enum ReadEntry {","impl ReadEntry {"),
 ("#[derive(Default)]\nstruct Signal","fn subscribe("),
 ("#[derive(Default)]\npub(super) struct Reads","impl Reads {"),
 ("    pub(super) fn forget_view(","    pub(super) fn pending("),
 ("    pub(super) fn invalidate(","\n}\n\nimpl Host {"),
 ]
 frags=[]
 for start,end in fragments:
  x=[sec(s,start,end) for s in b];assert x[0]==x[1],start;frags.append(x[0])
 out["loopback_source.rs"]="use anyhow::{Result,anyhow};\nuse serde_json::Value;\nuse std::{collections::{HashMap,BTreeMap},sync::{Arc,atomic::{AtomicBool,AtomicUsize,Ordering},mpsc::{self,Receiver,TryRecvError}},time::{Duration,Instant}};\nuse crate::{http_worker::Slot,decoder::decode_json,account::response_bytes,transport};\nconst MAX_IN_FLIGHT: usize = 4;\nstatic IN_FLIGHT: AtomicUsize = AtomicUsize::new(0);\n"+frags[0]+"type ReadTransfer=Transfer<(Value,usize)>;\n"+frags[1]+frags[2]+frags[3]+frags[4]+"impl Reads {\n"+frags[5]+frags[6]+"\n}\nimpl ReadTransfer {\n"+methods[0].replace("fn start_read_accounted(","fn start_read_accounted_old(",1)+"\n"+methods[1].replace("fn start_read_accounted(","fn start_read_accounted_new(",1)+"\n}\n"
 return out
def main():
 if sys.flags.optimize:raise SystemExit("assertions required")
 out=generate((PHASE/"candidate.patch").read_bytes())
 for name,source in out.items():
  raw=source.encode();path=PHASE/name
  if sys.argv[1:]==["--emit"]:
   path.parent.mkdir(parents=True,exist_ok=True)
   with path.open("xb") as f:f.write(raw)
  else:
   assert not sys.argv[1:] and path.is_file() and not path.is_symlink() and path.read_bytes()==raw,name
  print(name,len(raw),sha(raw))
if __name__=="__main__":main()
