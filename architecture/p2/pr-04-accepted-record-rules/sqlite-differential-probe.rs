use std::os::unix::fs::PermissionsExt;
use proteus_contracts::record_store::{
    AggregateCandidate, AggregateResult, AppendAccepted, LogId, ReadAccepted, RecordStoreFormat,
    RecordStoreInit, RecordStoreMode,
};
use uuid::Uuid;
fn key(id:u128)->Uuid { Uuid::from_u128(id) }
fn append(sequence:u64,id:u128,value:i32)->AppendAccepted {
    AppendAccepted{operation_id:key(id),expected_sequence:sequence,accepted:AggregateCandidate{
        schema_version:1,contract:"aggregate/v1".into(),input_sha256:"0".repeat(64),
        result:AggregateResult{count:1,sum:value.into(),min:value,max:value} }}
}
fn observed<T:serde::Serialize>(result:anyhow::Result<T>)->Result<Vec<u8>,String> {
    result.map(|v|serde_json::to_vec(&v).unwrap()).map_err(|e|e.to_string())
}
#[derive(Debug,PartialEq)]
struct Outcomes {
    rpc:Vec<(String,Result<Vec<u8>,String>)>,
    bytes:Vec<(i64,String,Vec<u8>)>,
}
macro_rules! run {
    ($store:ty) => {{
        let root=tempfile::tempdir().unwrap();
        std::fs::set_permissions(root.path(),std::fs::Permissions::from_mode(0o700)).unwrap();
        let init=RecordStoreInit{scope:key(5),log_id:LogId::from_uuid(key(6)),incarnation:key(7),
            format:RecordStoreFormat::SqliteAggregateV1,mode:RecordStoreMode::CreateNew};
        let mut store=<$store>::bind(root.path(),init).unwrap();
        let dbpath=root.path().join("record-store-v1").join(key(5).to_string()).join(key(6).to_string()).join("records.sqlite");
        let mut rpc=vec![];
        macro_rules! note {
            ($name:expr,$op:expr) => {{rpc.push(($name.to_owned(),observed($op)));}};
        }
        macro_rules! reject {
            ($name:expr,$op:expr,$err:expr) => {{
                let r=observed($op);
                assert_eq!(r.as_ref().unwrap_err(),$err,"{}",$name);
                rpc.push(($name.to_owned(),r));
            }};
        }
        let read=|id|ReadAccepted{operation_id:key(id)};
        note!("absent",store.accepted(read(50)));
        for n in 0..3 {note!(&format!("append-{n}"),store.append_accepted(append(n,n as u128+50,3+n as i32)));}
        let seq=store.append_accepted(append(0,50,3)).unwrap().sequence; assert_eq!(seq,1);
        note!("retry original",store.append_accepted(append(0,50,3)));
        reject!("retry different candidate",store.append_accepted(append(0,50,9)),"RecordStore retry conflicts with the original accepted result");
        reject!("retry different expected head",store.append_accepted(append(3,50,3)),"RecordStore retry conflicts with the original accepted result");
        reject!("new at wrong head",store.append_accepted(append(2,80,0)),"RecordStore expected sequence conflict or log limit");
        reject!("nil key before storage",store.append_accepted(append(0,0,1)),"invalid append operation id or sequence");
        for n in 49..54 {note!(&format!("read-{n}"),store.accepted(read(n)));}
        drop(store); store=<$store>::bind(root.path(),RecordStoreInit{mode:RecordStoreMode::OpenExisting,..init}).unwrap();
        note!("read after reopen",store.accepted(read(51)));
        let db=rusqlite::Connection::open(&dbpath).unwrap();
        let bytes:Vec<(i64,String,Vec<u8>)>=db.prepare("SELECT sequence,record_id,payload FROM journal ORDER BY sequence").unwrap()
           .query_map([],|r|Ok((r.get(0)?,r.get(1)?,r.get(2)?))).unwrap().collect::<Result<_,_>>().unwrap();
        assert_eq!(bytes.len(),3);
        let saved=bytes[2].2.clone();
        let change=|sequence:i64,data:&[u8]|db.execute("UPDATE journal SET payload=?2 WHERE sequence=?1",rusqlite::params![sequence,data]).unwrap();
        change(3,&vec![b'!';1025]);
        reject!("malformed tail beats matched receipt",store.accepted(read(50)),"RecordStore row too large");
        reject!("malformed tail beats absence",store.accepted(read(99)),"RecordStore row too large");
        reject!("malformed tail beats retry conflict",store.append_accepted(append(3,50,89)),"RecordStore row too large");
        reject!("malformed tail beats expected sequence",store.append_accepted(append(0,99,1)),"RecordStore row too large");
        let mut whitespace=saved.clone(); whitespace.push(b' '); change(3,&whitespace);
        reject!("valid but noncanonical suffix",store.accepted(read(50)),"invalid RecordStore receipt sequence or encoding");
        let mut wrongprev:serde_json::Value=serde_json::from_slice(&saved).unwrap();
        wrongprev["expected_sequence"]=serde_json::json!(1);
        change(3,&serde_json::to_vec(&wrongprev).unwrap());
        reject!("bad stored predecessor",store.accepted(read(50)),"invalid RecordStore receipt sequence or encoding");
        db.execute("DELETE FROM journal WHERE sequence=2",[]).unwrap();
        reject!("gap before malformed suffix",store.accepted(read(50)),"RecordStore sequence is invalid");
        db.execute("DELETE FROM journal WHERE sequence=3",[]).unwrap();
        reject!("sealed head before gap check",store.accepted(read(50)),"RecordStore committed head differs from journal");
        Outcomes{rpc,bytes}
    }};
}
fn main(){
    let old=run!(previous_05a::RecordStore); let new=run!(crate::RecordStore); assert_eq!(old,new);
    println!("paired SQLite backends (previous 05a; patched source): {} outcomes match byte/error exactly; {} ordered committed BLOB rows match; 1 additional retry sequence assertion per backend",new.rpc.len(),new.bytes.len());
    for (n,r) in new.rpc {println!("{}: {}",n,match r{Ok(b)=>format!("OK {} bytes",b.len()),Err(e)=>e});}
    for (seq,id,b) in new.bytes {println!("{seq}:{id}:{}",std::str::from_utf8(&b).unwrap());}
}
