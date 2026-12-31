use opencode_api::generated::*;use std::{collections::HashSet,hint::black_box};
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug)]struct MessageKey(u32);
struct PartIndex {message:MessageKey}
struct Transcript{items:Vec<SessionMessageInfo>,keys:Vec<MessageKey>,streaming:HashSet<(MessageKey,u8)>,parts:Option<Box<PartIndex>>}
impl Transcript {
 fn id_position(&self,id:&str)->Option<usize>{self.items.iter().rposition(|item|item.id()==id)}
 fn append(&mut self,item:SessionMessageInfo)->bool{self.items.push(item);true}
pub fn get(&self, id: &str) -> Option<&SessionMessageInfo> {
        self.id_position(id).map(|position| &self.items[position])
    }
pub(crate) fn upsert(&mut self, item: SessionMessageInfo) {
        match self.id_position(item.id()) {
            Some(position) => {
                if self.parts.as_ref().is_some_and(|index| index.message == self.keys[position]) {
                    self.parts = None;
                }
                self.streaming.retain(|(key, _)| *key != self.keys[position]);
                self.items[position] = item;
            }
            None => {
                self.append(item);
            }
        }
    }
#[inline(never)]
pub(crate) fn refresh_plain_inbox(&mut self, user: &SessionInboxUser) -> Option<MessageKey> {
        let payload = &user.payload;
        if payload.text.len() < 64 * 1024 || payload.files.is_some() || payload.agents.is_some()
            || payload.skills.is_some() || payload.metadata.is_some()
        {
            return None;
        }
        let position = self.id_position(user.id.as_str())?;
        let SessionMessageInfo::User(current) = &mut self.items[position] else { return None };
        if current.id != user.id || current.id.0.capacity() != user.id.0.len()
            || current.text.capacity() != payload.text.len() || current.files.is_some()
            || current.agents.is_some() || current.skills.is_some() || current.metadata.is_some()
        {
            return None;
        }
        current.time.created = user.time.created;
        current.text.clone_from(&payload.text);
        let key = self.keys[position];
        // The same invalidation as upsert, even when only text/time changed.
        if self.parts.as_ref().is_some_and(|index| index.message == key) {
            self.parts = None;
        }
        self.streaming.retain(|(stream, _)| *stream != key);
        Some(key)
    }
}
struct State {transcript:Transcript,changes:usize,eligible:bool}
impl State{
 fn transcript(&self,_:&SessionID)->Option<&Transcript>{Some(&self.transcript)}
 fn can_upsert_message(&self,_:&SessionID,_:&str)->bool{self.eligible}
 fn message_changed(&mut self,_:&SessionID,_:&SessionMessageID){self.changes+=1}
 fn upsert_message_allowed(&mut self,session:&SessionID,row:SessionMessageInfo){let id=SessionMessageID(row.id().to_owned());self.transcript.upsert(row);self.message_changed(session,&id);}
}
mod old{use super::*;
pub(super) fn projected_row(state: &State, item: &SessionInboxInfo) -> Option<(SessionID, SessionMessageInfo)> {
    if !matches!(item, SessionInboxInfo::User(_) | SessionInboxInfo::Synthetic(_)) {
        return None;
    }
    let session = SessionID::from(item.session_id());
    // An unfollowed transcript discards this row unless the client owns the submission.
    if !state.can_upsert_message(&session, item.id()) {
        return None;
    }
    row(item).map(|row| (session, row))
}
pub fn row(item: &SessionInboxInfo) -> Option<SessionMessageInfo> {
    Some(match item {
        SessionInboxInfo::User(item) => SessionMessageInfo::User(SessionMessageUser {
            id: item.id.clone(),
            r#type: tag::User,
            text: item.payload.text.clone(),
            files: item.payload.files.clone(),
            agents: item.payload.agents.clone(),
            skills: item.payload.skills.clone(),
            metadata: item.payload.metadata.clone(),
            time: item.time.clone(),
        }),
        SessionInboxInfo::Synthetic(item) => SessionMessageInfo::Synthetic(SessionMessageSynthetic {
            id: item.id.clone(),
            r#type: tag::Synthetic,
            text: item.payload.text.clone(),
            description: item.payload.description.clone(),
            metadata: item.payload.metadata.clone(),
            time: item.time.clone(),
        }),
        _ => return None,
    })
}
}
fn item(len:usize) -> SessionInboxInfo {
    let mut v:SessionInboxInfo=serde_json::from_value(serde_json::json!({"id":"pending-id","sessionID":"ses","type":"user","delivery":"queue","time":{"created":1},"payload":{"text":""}})).unwrap();
    if let SessionInboxInfo::User(u)=&mut v {u.payload.text="x".repeat(len)}
    v
}
fn changed_item(v:&mut SessionInboxInfo,mode:&str){
    let SessionInboxInfo::User(u)=v else{unreachable!()};
    match mode {
      "same"=>{},
      "last"=>{u.payload.text.pop();u.payload.text.push('z');},
      "first"=>{u.payload.text.replace_range(0..1,"z");},
      "short"=>{u.payload.text.truncate(u.payload.text.len()/2);},
      "time"=>{u.time.created=2.},
      "metadata"=>{u.payload.metadata=Some(Default::default())},
      "files"=>{u.payload.files=Some(Default::default())},
      "agents"=>{u.payload.agents=Some(Default::default())},
      "skills"=>{u.payload.skills=Some(Default::default())},
      _=>unreachable!()
    }
}
fn resident(v:&SessionInboxInfo)->Transcript{
    let current=old::row(v).unwrap();
    Transcript{items:vec![current],keys:vec![MessageKey(1)],streaming:HashSet::from([(MessageKey(1),0)]),parts:Some(Box::new(PartIndex{message:MessageKey(1)}))}
}
fn old_commit(state:&mut State,v:&SessionInboxInfo){
    if let Some((session,row))=old::projected_row(state,v){state.upsert_message_allowed(&session,row);}
}
fn new_commit(state:&mut State,v:&SessionInboxInfo){
    if let SessionInboxInfo::User(user)=v && user.payload.text.len() >= 64 * 1024
  && state.transcript.refresh_plain_inbox(user).is_some(){state.changes+=1;}else{old_commit(state,v);}
}
fn initial(v:&SessionInboxInfo)->State{State{transcript:resident(v),changes:0,eligible:true}}
#[test]
fn same_and_changed_routes(){
    for len in [1,128,65535,65536,65537,1048576]{
        for mode in ["same","first","last","short","time","files","agents","skills","metadata"]{
            let v=item(len);let mut incoming=v.clone();changed_item(&mut incoming,mode);
            let mut a=initial(&v);let mut b=initial(&v);let ptr=b.transcript.items[0].as_user().unwrap().text.as_ptr();
            old_commit(&mut a,&incoming);new_commit(&mut b,&incoming);
            assert_eq!(serde_json::to_vec(&a.transcript.items).unwrap(),serde_json::to_vec(&b.transcript.items).unwrap());
            assert_eq!(a.changes,b.changes);assert_eq!(a.transcript.keys,b.transcript.keys);assert_eq!(a.transcript.streaming,b.transcript.streaming);assert!(a.transcript.parts.is_none()&&b.transcript.parts.is_none());
            if len>=65536 && ["same","first","last","time"].contains(&mode) {assert_eq!(b.transcript.items[0].as_user().unwrap().text.as_ptr(),ptr)}
            // malformed unequal/unknown forms remain on ordinary row path.
        }
    }
}
trait TestUser{fn as_user(&self)->Option<&SessionMessageUser>;}
impl TestUser for SessionMessageInfo{fn as_user(&self)->Option<&SessionMessageUser>{if let Self::User(u)=self{Some(u)}else{None}}}
fn memory()->(u64,u64){let s=std::fs::read_to_string("/proc/self/status").unwrap();let val=|k:&str|s.lines().find_map(|l|l.strip_prefix(k)).unwrap().split_whitespace().next().unwrap().parse().unwrap();(val("VmHWM:"),val("VmRSS:"))}
fn main(){
 let a:Vec<_>=std::env::args().collect();let old=a[1]=="old";let len:usize=a[2].parse().unwrap();let loops:usize=a[3].parse().unwrap();let mode=&a[4];let v=item(len);let mut incoming=v.clone();changed_item(&mut incoming,mode);let mut state=initial(&v);
 let before=memory();let t=std::time::Instant::now();for i in 0..loops {
    // Alternating changed inputs keeps the real changed path hot.
    let item=if i%2==0{&incoming}else{&v};if old{old_commit(black_box(&mut state),black_box(item))}else{new_commit(black_box(&mut state),black_box(item))}
 }
 let elapsed=t.elapsed().as_nanos();black_box(&state);let after=memory();println!("{elapsed} {} {} {} {}",before.0,before.1,after.0,after.1);
}
