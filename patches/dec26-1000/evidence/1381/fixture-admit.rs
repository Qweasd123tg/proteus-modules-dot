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
struct Record{transcript:Option<Transcript>,pending:Vec<SessionInboxInfo>}
struct Sessions{record:Record}
impl Sessions{fn entry(&mut self,_:&str)->usize{0}}
impl std::ops::Index<usize> for Sessions{type Output=Record;fn index(&self,_:usize)->&Record{&self.record}}
impl std::ops::IndexMut<usize> for Sessions{fn index_mut(&mut self,_:usize)->&mut Record{&mut self.record}}
struct Touched;impl Touched{const PENDING:usize=1;}
struct State{sessions:Sessions,changes:usize,eligible:bool}
impl State{
 fn is_missing(&self,_:&str)->bool{false}
 fn can_upsert_message(&self,_:&SessionID,_:&str)->bool{self.eligible}
 fn touch_key(&mut self,_:usize,_:usize){self.changes+=1}
 fn touch_message(&mut self,_:usize,_:MessageKey){self.changes+=1}
 fn upsert_message_allowed(&mut self,_:&SessionID,row:SessionMessageInfo){self.sessions[0].transcript.as_mut().unwrap().upsert(row);self.changes+=1;}
}
fn projected_row(state: &State, item: &SessionInboxInfo) -> Option<(SessionID, SessionMessageInfo)> {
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
impl State{pub(crate) fn admit_old(&mut self, item: SessionInboxInfo) {
        // A session the store found missing shows nothing, whatever arrives late (model O9).
        if self.is_missing(item.session_id()) {
            return;
        }
        let key = self.sessions.entry(item.session_id());
        // Pending takes the original; only the transcript projection needs a copy.
        let projected = projected_row(self, &item);
        let pending = &mut self.sessions[key].pending;
        match pending.iter().position(|entry| entry.id() == item.id()) {
            Some(at) => pending[at] = item,
            None => pending.push(item),
        }
        self.touch_key(key, Touched::PENDING);
        if let Some((session, row)) = projected {
            self.upsert_message_allowed(&session, row);
        }
    }
pub(crate) fn admit_new(&mut self, item: SessionInboxInfo) {
        // A session the store found missing shows nothing, whatever arrives late (model O9).
        if self.is_missing(item.session_id()) {
            return;
        }
        let key = self.sessions.entry(item.session_id());
        // Pending takes the original; only the transcript projection needs a copy.
        // An existing transcript is already followed. Reuse only a
        // precisely sized plain-text row; any other payload still projects.
        let reused = match &item {
            SessionInboxInfo::User(user) if user.payload.text.len() >= 64 * 1024 => self.sessions[key].transcript.as_mut()
                .and_then(|transcript| transcript.refresh_plain_inbox(user)),
            _ => None,
        };
        let projected = if reused.is_some() { None } else { projected_row(self, &item) };
        let pending = &mut self.sessions[key].pending;
        match pending.iter().position(|entry| entry.id() == item.id()) {
            Some(at) => pending[at] = item,
            None => pending.push(item),
        }
        self.touch_key(key, Touched::PENDING);
        if let Some(message) = reused {
            self.touch_message(key, message);
        } else if let Some((session, row)) = projected {
            self.upsert_message_allowed(&session, row);
        }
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
    let current=row(v).unwrap();
    Transcript{items:vec![current],keys:vec![MessageKey(1)],streaming:HashSet::from([(MessageKey(1),0)]),parts:Some(Box::new(PartIndex{message:MessageKey(1)}))}
}
fn initial(v:&SessionInboxInfo)->State{State{sessions:Sessions{record:Record{transcript:Some(resident(v)),pending:vec![v.clone()]}},changes:0,eligible:true}}
#[test]fn admit_equivalence(){
 for len in [1,128,65535,65536,65537,1048576]{
  for mode in ["same","first","last","short","time","files","agents","skills","metadata"]{
    let v=item(len);let mut incoming=v.clone();changed_item(&mut incoming,mode);let mut a=initial(&v);let mut b=initial(&v);
    a.admit_old(incoming.clone());b.admit_new(incoming);
    let aa=a.sessions[0].transcript.as_ref().unwrap();let bb=b.sessions[0].transcript.as_ref().unwrap();
    assert_eq!(serde_json::to_vec(&aa.items).unwrap(),serde_json::to_vec(&bb.items).unwrap());
    assert_eq!(a.sessions[0].pending,b.sessions[0].pending);assert_eq!(a.changes,b.changes);assert_eq!(aa.keys,bb.keys);assert_eq!(aa.streaming,bb.streaming);assert!(aa.parts.is_none()&&bb.parts.is_none());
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
    let item=if i%2==0{&incoming}else{&v};if old{black_box(&mut state).admit_old(black_box(item).clone())}else{black_box(&mut state).admit_new(black_box(item).clone())}
 }
 let elapsed=t.elapsed().as_nanos();black_box(&state);let after=memory();println!("{elapsed} {} {} {} {}",before.0,before.1,after.0,after.1);
}
