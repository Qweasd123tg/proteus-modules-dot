use serde::{Deserialize,Serialize};use uuid::Uuid;use std::collections::BTreeMap;
#[derive(Clone, Serialize, Deserialize)]
pub struct Chat {
    pub id: String,
    pub title: String,
    pub workspace: String,
    /// An opaque, service-local ID distinguishes folders with the same name.
    pub project: Uuid,
    pub running: bool,
    pub pending: usize,
    pub updated_at_ms: u64,
}


const MAX_FRAME:usize=4*1024*1024;
#[derive(Debug, Clone, Copy, PartialEq, Eq)]enum Failure{Protocol}
type Result<T>=std::result::Result<T,Failure>;
#[derive(Deserialize)]
#[serde(tag="type",rename_all="snake_case")]
enum Reply{Chats{chats:Vec<Chat>,#[serde(default)]folders:bool,#[serde(default)]summaries:bool}}
fn valid(s:&str)->bool{!s.is_empty()&&s.len()<=512&&!s.chars().any(char::is_control)}
fn validate_reply(frame:Reply)->Result<Reply>{match &frame{Reply::Chats{chats,..}if !chats.iter().all(|c|valid(&c.id))=>Err(Failure::Protocol),_=>Ok(frame)}}
fn parse(bytes:&[u8])->Result<Reply>{if bytes.is_empty()||bytes.len()>=MAX_FRAME{return Err(Failure::Protocol)}let frame=serde_json::from_slice(bytes).map_err(|_|Failure::Protocol)?;validate_reply(frame)}
fn decode_catalog_rows<'de, D, T>(de: D) -> std::result::Result<Vec<T>, D::Error>
where
    D: serde::Deserializer<'de>,
    T: Deserialize<'de>,
{
    let mut rows = decode_buffered_rows::<D, T, 0>(de, |row| row)?;
    // The legacy Content tree knows the incoming sequence length before it
    // reserves. Match its final footprint even for non-power-of-two lists.
    rows.shrink_to_fit();
    Ok(rows)
}

fn decode_buffered_rows<'de, D, T, const COMPACT_LIMIT: usize>(
    de: D, mut project: impl FnMut(T) -> T,
) -> std::result::Result<Vec<T>, D::Error>
where
    D: serde::Deserializer<'de>,
    T: Deserialize<'de>,
{
    // Keep the generic parser's Serde Content checks on each row and its
    // nested fields, including unknown values. Don't hold everyone's
    // intermediate tree until the last row has been read.
    #[derive(Deserialize)]
    #[serde(untagged)]
    enum BufferedRow<T> {
        Value(T),
    }

    decode_projected_rows::<D, BufferedRow<T>, T, _, COMPACT_LIMIT, { usize::MAX }>(
        de, |BufferedRow::Value(row)| project(row),
    )
}

fn decode_projected_rows<'de, D, W, T, F, const LIMIT: usize, const STEP: usize>(
    de: D, project: F,
) -> std::result::Result<Vec<T>, D::Error>
where
    D: serde::Deserializer<'de>,
    W: Deserialize<'de>,
    F: FnMut(W) -> T,
{
    struct Rows<W, T, F, const LIMIT: usize, const STEP: usize>(F, std::marker::PhantomData<fn(W) -> T>);
    impl<'de, W, T, F, const LIMIT: usize, const STEP: usize> serde::de::Visitor<'de> for Rows<W, T, F, LIMIT, STEP>
    where
        W: Deserialize<'de>,
        F: FnMut(W) -> T,
    {
        type Value = Vec<T>;

        fn expecting(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
            f.write_str("reply rows")
        }

        fn visit_seq<A: serde::de::SeqAccess<'de>>(mut self, mut seq: A) -> std::result::Result<Self::Value, A::Error> {
            let mut rows = Vec::new();
            while let Some(row) = seq.next_element::<W>()? {
                // JSON doesn't report the length. Fixed-budget history pages
                // needn't reserve 128 entries for 100 rows. Catalogs, which
                // have no fixed row budget, keep normal geometric growth.
                if rows.len() == rows.capacity() && rows.len() < LIMIT {
                    let initial = if STEP == usize::MAX { 4 } else { 2 };
                    let capacity = (2 * rows.len()).max(initial)
                        .min(rows.len().saturating_add(STEP)).min(LIMIT);
                    rows.reserve_exact(capacity - rows.len());
                }
                rows.push((self.0)(row));
            }
            Ok(rows)
        }
    }
    de.deserialize_seq(Rows::<W, T, F, LIMIT, STEP>(project, std::marker::PhantomData))
}

// Including its required trailing newline, a body of this size or larger
// is worth decoding one row at a time. Small catalogs skip speculation.
const MIN_DIRECT_CATALOG_BODY: usize = 8 * 1024;

#[derive(Deserialize)]
#[serde(rename_all = "snake_case")]
enum CatalogReplyKind {
    Chats,
}

#[derive(Deserialize)]
struct DirectCatalogReply {
    #[serde(rename = "type")]
    _kind: CatalogReplyKind,
    #[serde(deserialize_with = "decode_catalog_rows")]
    chats: Vec<Chat>,
    #[serde(default)]
    folders: bool,
    #[serde(default)]
    summaries: bool,
    #[serde(flatten)]
    _extra: BTreeMap<String, serde::de::IgnoredAny>,
}

fn parse_catalog_rpc(bytes: &[u8]) -> Result<Reply> {
    let bytes = bytes.strip_suffix(b"\n").ok_or(Failure::Protocol)?;
    // A large catalog does not need both the complete JSON tree and the
    // decoded rows resident at once. Preserve the maximum frame bound and
    // the established parser for other replies or shapes.
    if bytes.len() < MAX_FRAME
        && let Ok(DirectCatalogReply { chats, folders, summaries, .. }) = serde_json::from_slice(bytes)
    {
        return validate_reply(Reply::Chats { chats, folders, summaries });
    }
    parse(bytes)
}

fn decode_catalog_direct<'de,D:serde::Deserializer<'de>>(de:D)->std::result::Result<Vec<Chat>,D::Error>{
 #[derive(Deserialize)]
 struct CatalogChat {
  id:String,title:String,workspace:String,project:Uuid,running:bool,pending:usize,updated_at_ms:u64,
  #[serde(flatten)] _extra:BTreeMap<String,serde::de::IgnoredAny>,
 }
 let mut rows=decode_projected_rows::<D,CatalogChat,Chat,_,0,{usize::MAX}>(de,|c|Chat{id:c.id,title:c.title,workspace:c.workspace,project:c.project,running:c.running,pending:c.pending,updated_at_ms:c.updated_at_ms})?;
 rows.shrink_to_fit();Ok(rows)
}
#[derive(Deserialize)]
struct NewCatalogReply{
 #[serde(rename="type")] _kind:CatalogReplyKind,
 #[serde(deserialize_with="decode_catalog_direct")] chats:Vec<Chat>,
 #[serde(default)]folders:bool,#[serde(default)]summaries:bool,
 #[serde(flatten)] _extra:BTreeMap<String,serde::de::IgnoredAny>,
}
fn parse_new(bytes:&[u8])->Result<Reply>{
 let bytes=bytes.strip_suffix(b"\n").ok_or(Failure::Protocol)?;
 if bytes.len()<MAX_FRAME && let Ok(NewCatalogReply{chats,folders,summaries,..})=serde_json::from_slice(bytes){
  return validate_reply(Reply::Chats{chats,folders,summaries});
 }
 parse(bytes)
}
fn signature(r:Result<Reply>)->Option<Vec<u8>>{r.ok().map(|Reply::Chats{chats,folders,summaries}|serde_json::to_vec(&(chats,folders,summaries)).unwrap())}
fn row(i:usize,escaped:bool)->Chat{
 Chat{id:format!("opaque-chat-{i:012}"),title:if escaped{format!("Диалог {i} \"quoted\"\nline \\path 🦀")}else{format!("Session about performance optimization {i:012}")},workspace:if escaped{"/home/Протеус/проект \"A\"\n".into()}else{"/home/user/Code/Proteus/workspace".into()},project:Uuid::from_u128((i%12+1)as u128),running:i%31==0,pending:i%3,updated_at_ms:123456789+i as u64}
}
fn bytes(n:usize,escaped:bool)->Vec<u8>{
 let chats:Vec<_>=(0..n).map(|i|row(i,escaped)).collect();
 #[derive(Serialize)]struct Envelope{#[serde(rename="type")]kind:&'static str,chats:Vec<Chat>,folders:bool,summaries:bool}
 let mut bytes=serde_json::to_vec(&Envelope{kind:"chats",chats,folders:true,summaries:true}).unwrap();bytes.push(b'\n');bytes
}
fn main(){
 use std::{hint::black_box,time::Instant,hash::{Hash,Hasher}};
 let args:Vec<_>=std::env::args().collect();if args[1]=="test"{tests::valid_catalogs();tests::malformed_and_aliases();tests::random_mutations();direct_catalog_keeps_tagged_row_bytes_capacity_and_unknown_field_checks();println!("valid and malformed parity passed");return}let n:usize=args[1].parse().unwrap();let escaped=args[2]=="1";let rounds:usize=args[3].parse().unwrap();
 let input=bytes(n,escaped);assert!(input.len()<MAX_FRAME);
 let decode=if cfg!(candidate){parse_new}else{parse_catalog_rpc};
 let check=signature(decode(&input)).unwrap();let mut h=std::collections::hash_map::DefaultHasher::new();check.hash(&mut h);let hash=h.finish();drop(check);
 let now=Instant::now();for _ in 0..rounds{black_box(decode(black_box(&input)).unwrap());}
 println!("{n} {escaped} {} {:.2} {hash}",input.len(),now.elapsed().as_nanos()as f64/rounds as f64)
}
mod tests{
 use super::*;
 fn check(s:&[u8]){
  let a=parse_catalog_rpc(s);let b=parse_new(s);
  if let (Ok(Reply::Chats{chats:a,..}),Ok(Reply::Chats{chats:b,..}))=(&a,&b){
   assert_eq!(a.capacity(),b.capacity());
   for (x,y) in a.iter().zip(b){assert_eq!([x.id.capacity(),x.title.capacity(),x.workspace.capacity()],[y.id.capacity(),y.title.capacity(),y.workspace.capacity()]);}
  }
  assert_eq!(signature(a),signature(b),"{}",String::from_utf8_lossy(s));
 }
 pub fn valid_catalogs(){
  for n in [0,1,7,64,100,512,4096,10000]{
   for esc in [false,true]{let b=bytes(n,esc);check(&b);}
  }
 }
 pub fn malformed_and_aliases(){
  let base=r#"{"id":"abc","title":"title","workspace":"space","project":"00000000-0000-0000-0000-000000000001","running":false,"pending":0,"updated_at_ms":0}"#;
  let envelope=|row:&str,extra:&str|format!(r#"{{"type":"chats","chats":[{row}],{extra}"folders":true,"summaries":true}}"#)+"\n";
  for key in ["id","title","workspace","project","running","pending","updated_at_ms"]{
   for value in [r#""abc""#,"null","true","false","0","-1","1.0","1e0","1e999","18446744073709551615","18446744073709551616","-9223372036854775809","[]","{}","[1,2,3]",r#""\uD800""#,r#""\uDC00""#,r#""\uD83D\uDE80""#,r#""00000000-0000-0000-0000-000000000001""#,r#""urn:uuid:00000000-0000-0000-0000-000000000001""#,r#""{00000000-0000-0000-0000-000000000001}""#,r#""00000000000000000000000000000001""#]{
    let v:serde_json::Value=serde_json::from_str(base).unwrap();let old=serde_json::to_string(&v[key]).unwrap();
    let target=format!("\"{key}\":{old}");let replacement=format!("\"{key}\":{value}");
    let row=base.replace(&target,&replacement);check(envelope(&row,"").as_bytes());
    let duplicate=format!("{},\"{key}\":{value}}}",&base[..base.len()-1]);check(envelope(&duplicate,"").as_bytes());
   }
  }
  for unknown in ["null","true","-1","1.1","1e999","18446744073709551616",r#""\uD800""#,"[1,2,3]",r#"{"a":1,"a":2}"#,r#"{"bad":1e999}"#,r#"{"bad":"\uD800"}"#,r#"[{"a":1},{"x":"\uDC00"}]"#]{
   let row=format!("{},\"unknown\":{unknown}}}",&base[..base.len()-1]);check(envelope(&row,"").as_bytes());
   let row=format!("{},\"unknown\":{unknown},\"unknown\":null}}",&base[..base.len()-1]);check(envelope(&row,"").as_bytes());
   let top=format!("\"unknown\":{unknown},");check(envelope(base,&top).as_bytes());
  }
  for extra in [r#""folders":false,"#,r#""summaries":true,"#,r#""type":"chats","#,r#""chats":[],"#]{check(envelope(base,extra).as_bytes());}
  for row in ["[]","null","true",r#"["abc","title","space","00000000-0000-0000-0000-000000000001",false,0,0]"#]{
   check(envelope(row,"").as_bytes());
  }
  let deep="[".repeat(150)+"0"+&"]".repeat(150);let row=format!("{},\"x\":{deep}}}",&base[..base.len()-1]);check(envelope(&row,"").as_bytes());
  let mut invalid=envelope(base,"").into_bytes();invalid[30]=0xff;check(&invalid);
 }
 pub fn random_mutations(){
  let original=bytes(8,true);
  let mut seed=0x51a7c0deu64;
  let mut next=||{seed^=seed<<13;seed^=seed>>7;seed^=seed<<17;seed};
  let alphabet=b"0123456789abcdef-+eE.,:[]{}\"nrtu 
	";
  for i in 0..20000{
   let mut b=original.clone();let edits=1+(next()%4)as usize;
   for _ in 0..edits{
    let at=(next() as usize)%b.len();
    let ch=alphabet[(next()as usize)%alphabet.len()];
    match next()%4{0=>b[at]=ch,1=>{b.insert(at,ch);},2=>{b.remove(at);},_=>{if at+1<b.len(){b.swap(at,at+1);}}}
   }
   check(&b);
   if i%1000==0{check(&original[..((next()as usize)%original.len()).max(1)]);}
  }
 }

}

fn parse_rpc(bytes:&[u8])->Result<Reply>{parse(bytes.strip_suffix(b"\n").ok_or(Failure::Protocol)?)}
fn direct_catalog_keeps_tagged_row_bytes_capacity_and_unknown_field_checks() {
    fn signature(reply: Result<Reply>) -> Option<(Vec<u8>, usize, Vec<[usize; 3]>)> {
        let Reply::Chats { chats, folders, summaries } = reply.ok()? else { return None };
        let bytes = serde_json::to_vec(&(&chats, folders, summaries)).unwrap();
        let capacities = chats.iter().map(|c| [c.id.capacity(), c.title.capacity(), c.workspace.capacity()]).collect();
        Some((bytes, chats.capacity(), capacities))
    }
    let rows: Vec<_> = (0..81).map(|i| serde_json::json!({
        "id": format!("opaque-{i}"),
        "title": format!("Диалог \"{i}\"\n🦀"),
        "workspace": "/home/Proteus/проект",
        "project": Uuid::from_u128(i as u128 + 1),
        "running": i % 2 == 0,
        "pending": i,
        "updated_at_ms": 123456789_u64 + i as u64,
        "unknown": {"rows": [{"number": 42}]},
    })).collect();
    let mut bytes = serde_json::to_vec(&serde_json::json!({
        "type": "chats", "chats": rows, "folders": true, "summaries": true,
    })).unwrap();
    bytes.push(b'\n');
    assert!(bytes.len() > MIN_DIRECT_CATALOG_BODY);
    assert_eq!(signature(parse_rpc(&bytes)), signature(parse_new(&bytes)));

    let row = r#"{"id":"abc","title":"t","workspace":"w","project":"00000000-0000-0000-0000-000000000001","running":false,"pending":0,"updated_at_ms":0}"#;
    for extra in [
        r#""unknown":[{"x":1,"x":2}]"#,
        r#""unknown":{"number":1e999}"#,
        r#""unknown":"\uD800""#,
        r#""unknown":null,"unknown":false"#,
        r#""pending":1"#,
        r#""project":null"#,
    ] {
        let changed = format!(r#"{{"type":"chats","chats":[{row_without_close},{extra}}}]}}"#, row_without_close = &row[..row.len()-1]) + "\n";
        assert_eq!(signature(parse_rpc(changed.as_bytes())), signature(parse_new(changed.as_bytes())));
    }
}

