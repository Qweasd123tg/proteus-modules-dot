
mod path;use path::Flavor;
use std::sync::Arc;
use std::borrow::Cow;
#[derive(Clone,Debug,PartialEq)] struct LocationRef;
#[derive(Clone)] struct PromptBase64(String);
#[derive(Clone)] struct UriSource{uri:String}
#[derive(Clone)] enum PromptFileSource{Inline(()),Uri(UriSource)}
#[derive(Clone)] struct PromptMention{text:String}
#[derive(Clone)] struct PromptFileAttachment{data:PromptBase64,mime:String,source:PromptFileSource,name:Option<String>,description:Option<String>,mention:Option<PromptMention>}
#[derive(Clone)] struct SessionMessageUser{id:Id,files:Option<Vec<PromptFileAttachment>>}
#[derive(Clone)] struct Id(String);
#[derive(Clone)] struct ToolFileContent{uri:String,mime:String,name:Option<Option<String>>}
#[derive(Clone)] enum ToolContent{File(ToolFileContent),Text}
#[derive(Clone)] struct SessionMessageAssistantTool{id:String,state:Vec<ToolContent>}
#[derive(Clone)] enum SessionMessageAssistantContentItem{Tool(SessionMessageAssistantTool),Text}
#[derive(Clone)] struct Assistant{id:Id,content:Vec<SessionMessageAssistantContentItem>}
#[derive(Clone)] struct Synthetic{id:Id,text:String,metadata:Option<()>}
#[derive(Clone)] enum SessionMessageInfo{User(SessionMessageUser),Assistant(Assistant),Synthetic(Synthetic),System(Id)}
impl SessionMessageInfo{fn id(&self)->&str{match self{Self::User(x)=>&x.id.0,Self::Assistant(x)=>&x.id.0,Self::Synthetic(x)=>&x.id.0,Self::System(x)=>&x.0}}}
fn tool_display_content(s:&Vec<ToolContent>)->Cow<'_,[ToolContent]>{Cow::Borrowed(s)}
// Archive and synthetic are not exercised in the memory benchmark; native test covers these concrete models.
fn archived_uri(_: &str,_:&str)->Option<Arc<str>>{None}
fn generated(_: &str,_:&str,_:Option<&()>,_:Option<&LocationRef>,_:bool)->Option<MediaItem>{None}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum MediaKind {
    Image,
    Video,
    Other,
}

impl MediaKind {
    /// `KIND_NAMES`.
    fn name(self) -> &'static str {
        match self {
            Self::Image => "Image",
            Self::Video => "Video",
            Self::Other => "File",
        }
    }

    /// The kind as the tile label writes it: `image`, `video` or `other`.
    pub fn label(self) -> &'static str {
        match self {
            Self::Image => "image",
            Self::Video => "video",
            Self::Other => "other",
        }
    }
}

#[derive(Clone, Debug, PartialEq)]
pub struct MediaItem {
    /// Stable for the same message and position, so a clicked item can be found again in a collected gallery.
    pub id: String,
    pub kind: MediaKind,
    pub mime: String,
    /// A `data:` URI, a `media:<hash>` ref, a [`lazy_uri`], or a `file://` URL of a file on the server's machine.
    /// Shared: a `data:` URI holds the whole file, and the strip, its tiles, the gallery and the viewer all keep the item.
    pub uri: std::sync::Arc<str>,
    pub name: Option<String>,
    /// An absolute path on this terminal's machine, such as a composer draft's file. Preferred when it exists.
    pub path: Option<String>,
    /// The `file://` URL of the file on the server's machine that a sent attachment's `uri` holds a copy of.
    pub source: Option<String>,
    /// The Location a `file://` uri lies in, so a remote server can still read it.
    pub location: Option<LocationRef>,
}

/// `MEDIA_EXTENSIONS`.
pub const MEDIA_EXTENSIONS: &[(&str, &str)] = &[
    (".gif", "image/gif"),
    (".jpeg", "image/jpeg"),
    (".jpg", "image/jpeg"),
    (".png", "image/png"),
    (".webp", "image/webp"),
    (".mp4", "video/mp4"),
    (".mov", "video/quicktime"),
    (".m4v", "video/x-m4v"),
];

/// The video types `<video>` opens: MP4, MOV and M4V.
const PLAYABLE: &[&str] = &["video/mp4", "video/quicktime", "video/x-m4v"];

/// `mediaMime`: the type of a name's extension, in the flavor of its paths.
pub fn media_mime(name: &str, flavor: Flavor) -> Option<&'static str> {
    let extension = extension(flavor.basename(name))?.to_lowercase();
    MEDIA_EXTENSIONS.iter().find(|(known, _)| *known == extension).map(|(_, mime)| *mime)
}

/// `path.extname`: from the last `.` of the base name that is not its first character.
fn extension(base: &str) -> Option<&str> {
    let dot = base.rfind('.').filter(|dot| *dot > 0)?;
    Some(&base[dot..])
}

/// `mediaKind`: the kind from the mime type, or from the name's extension when it is missing or generic.
pub fn media_kind(mime: &str, name: Option<&str>) -> MediaKind {
    let mime = mime.to_lowercase();
    if mime.starts_with("image/") {
        return MediaKind::Image;
    }
    if mime.starts_with("video/") {
        return MediaKind::Video;
    }
    if !mime.is_empty() && mime != "application/octet-stream" {
        return MediaKind::Other;
    }
    name.and_then(|name| media_mime(name, Flavor::NATIVE)).map_or(MediaKind::Other, |mime| media_kind(mime, None))
}

pub fn message_media(
    message: &SessionMessageInfo,
    location: Option<&LocationRef>,
    local_server: bool,
) -> Vec<MediaItem> {
    project_message_media(message, location, local_server, None)
}

pub fn archived_message_media(
    message: &SessionMessageInfo,
    location: Option<&LocationRef>,
    local_server: bool,
    session: &str,
) -> Vec<MediaItem> {
    project_message_media(message, location, local_server, Some(session))
}

fn project_message_media(
    message: &SessionMessageInfo,
    location: Option<&LocationRef>,
    local_server: bool,
    archive: Option<&str>,
) -> Vec<MediaItem> {
    match message {
        SessionMessageInfo::User(user) => user_files::<false>(&user.id.0, user.files.as_deref(), archive, &[]),
        SessionMessageInfo::Assistant(assistant) => assistant
            .content
            .iter()
            .flat_map(|part| match part {
                SessionMessageAssistantContentItem::Tool(tool) => match archive {
                    Some(_) => project_tool_media(&assistant.id.0, tool, &[], archive),
                    None => tool_media(&assistant.id.0, tool),
                },
                _ => Vec::new(),
            })
            .collect(),
        SessionMessageInfo::Synthetic(synthetic) => {
            generated(&synthetic.id.0, &synthetic.text, synthetic.metadata.as_ref(), location, local_server)
                .into_iter()
                .collect()
        }
        _ => Vec::new(),
    }
}

pub fn message_has_media(
    message: &SessionMessageInfo,
    location: Option<&LocationRef>,
    local_server: bool,
) -> bool {
    match message {
        SessionMessageInfo::User(user) => user.files.as_deref().unwrap_or_default().iter().any(|file| {
            media_kind(&file.mime, file.name.as_deref()) != MediaKind::Other
        }),
        SessionMessageInfo::Assistant(assistant) => assistant.content.iter().any(|part| {
            let SessionMessageAssistantContentItem::Tool(tool) = part else { return false };
            tool_display_content(&tool.state).iter().filter_map(display_tool_file).any(|file| {
                media_kind(&file.mime, file.name.as_ref().and_then(Option::as_deref)) != MediaKind::Other
            })
        }),
        SessionMessageInfo::Synthetic(synthetic) => {
            generated(&synthetic.id.0, &synthetic.text, synthetic.metadata.as_ref(), location, local_server).is_some()
        }
        _ => false,
    }
}

pub fn user_media(user: &SessionMessageUser) -> Vec<MediaItem> {
    user_files::<false>(&user.id.0, user.files.as_deref(), None, &[])
}

/// Share only exactly unchanged attachment bytes; metadata and item IDs
/// come from the current message, not from an old strip.
pub fn user_media_reusing(user: &SessionMessageUser, prior: &[MediaItem]) -> Vec<MediaItem> {
    user_files::<true>(&user.id.0, user.files.as_deref(), None, prior)
}

fn user_files<const REUSE: bool>(
    id: &str,
    files: Option<&[PromptFileAttachment]>,
    archive: Option<&str>,
    prior: &[MediaItem],
) -> Vec<MediaItem> {
    let mut prior = prior.iter();
    visible_files(files.unwrap_or_default())
        .filter_map(|(index, file)| {
            item(&file.mime, file.name.as_deref(), || {
                let source = match &file.source {
                    PromptFileSource::Uri(source) if has_file_scheme(&source.uri) => Some(source.uri.clone()),
                    _ => None,
                };
                let uri = if REUSE
                    && let Some(previous) = prior.next()
                    && archive.is_none()
                    && matches_attachment_uri(&previous.uri, file)
                {
                    Arc::clone(&previous.uri)
                } else {
                    let uri = attachment_uri(file);
                    archive.and_then(|session| archived_uri(session, &uri)).unwrap_or_else(|| uri.into())
                };
                (format!("{id}:file:{index}"), uri, source)
            })
        })
        .collect()
}

/// The images and videos a tool call returned.
pub fn tool_media(message: &str, tool: &SessionMessageAssistantTool) -> Vec<MediaItem> {
    tool_media_reusing(message, tool, &[])
}

/// The mounted strip can keep identical bytes without giving up its own item IDs or metadata.
pub fn tool_media_reusing(
    message: &str,
    tool: &SessionMessageAssistantTool,
    prior: &[MediaItem],
) -> Vec<MediaItem> {
    project_tool_media(message, tool, prior, None)
}

fn project_tool_media(
    message: &str,
    tool: &SessionMessageAssistantTool,
    prior: &[MediaItem],
    archive: Option<&str>,
) -> Vec<MediaItem> {
    let mut prior = prior.iter();
    tool_display_content(&tool.state)
        .iter()
        .enumerate()
        .filter_map(|(index, content)| {
            let file = display_tool_file(content)?;
            item(&file.mime, file.name.as_ref().and_then(Option::as_deref), || {
                let uri = prior.next().filter(|last| last.uri.as_ref() == file.uri.as_str()).map_or_else(
                    || {
                        archive
                            .and_then(|session| archived_uri(session, &file.uri))
                            .unwrap_or_else(|| Arc::from(file.uri.as_str()))
                    },
                    |last| Arc::clone(&last.uri),
                );
                (format!("{message}:tool:{}:{index}", tool.id), uri, None)
            })
        })
        .collect()
}

pub fn display_tool_file(content: &ToolContent) -> Option<&ToolFileContent> {
    match content {
        ToolContent::File(file)
            if (file.uri.starts_with("data:") && !file.uri.ends_with(',')) || media_hash(&file.uri).is_some() =>
        {
            Some(file)
        }
        _ => None,
    }
}

pub fn attachment_uri(file: &PromptFileAttachment) -> String {
    match media_hash(&file.data.0) {
        Some(_) => file.data.0.clone(),
        None => format!("data:{};base64,{}", file.mime, file.data.0),
    }
}

/// Compare the same URI that attachment_uri would build, without copying
/// its potentially large inline payload.
pub fn matches_attachment_uri(uri: &str, file: &PromptFileAttachment) -> bool {
    let data = file.data.0.as_str();
    if media_hash(data).is_some() {
        return uri == data;
    }
    uri.strip_prefix("data:")
        .and_then(|rest| rest.strip_prefix(file.mime.as_str()))
        .and_then(|rest| rest.strip_prefix(";base64,"))
        .is_some_and(|payload| payload == data)
}

/// `deduplicateVisibleImages` over a user message's files, with each file's original index.
pub fn visible_files(files: &[PromptFileAttachment]) -> impl Iterator<Item = (usize, &PromptFileAttachment)> {
    AttachmentDisplay::Gallery.files(files)
}

#[derive(Clone, Copy)]
pub enum AttachmentDisplay {
    Gallery,
    Images,
}

impl AttachmentDisplay {
    pub fn files(self, files: &[PromptFileAttachment]) -> impl Iterator<Item = (usize, &PromptFileAttachment)> {
        let mut seen = Vec::new();
        files.iter().enumerate().filter(move |(_, file)| {
            if !file.mime.starts_with("image/") {
                return matches!(self, Self::Gallery);
            }
            let Some(mention) = &file.mention else { return true };
            // The older image strip also deduplicates empty mentions; the gallery does not.
            if !matches!(file.source, PromptFileSource::Inline(_))
                || (mention.text.is_empty() && matches!(self, Self::Gallery))
            {
                return true;
            }
            let key = (&file.mime, &file.name, &file.description, &mention.text, &file.data.0);
            if seen.contains(&key) {
                return false;
            }
            seen.push(key);
            true
        })
    }
}

/// Only build the display URI after admission. Non-media attachments can carry large inline payloads.
fn item(
    mime: &str,
    name: Option<&str>,
    build: impl FnOnce() -> (String, std::sync::Arc<str>, Option<String>),
) -> Option<MediaItem> {
    let kind = media_kind(mime, name);
    (kind != MediaKind::Other).then(|| {
        let (id, uri, source) = build();
        MediaItem {
            id,
            kind,
            mime: mime.to_owned(),
            uri,
            name: name.map(str::to_owned),
            path: None,
            source,
            location: None,
        }
    })
}

pub fn media_hash(uri: &str) -> Option<&str> {
    let hash = uri.strip_prefix("media:")?;
    (hash.len() == 64 && hash.bytes().all(|byte| matches!(byte, b'0'..=b'9' | b'a'..=b'f'))).then_some(hash)
}

fn has_file_scheme(uri: &str) -> bool {
    uri.get(..5).is_some_and(|scheme| scheme.eq_ignore_ascii_case("file:"))
}

/// `decodeURIComponent`, or `None` for a malformed escape.
type Group = (String, Option<Vec<MediaItem>>);

#[derive(Default)]
struct Revert {
    /// The boundary while it is still ahead.
    boundary: Option<String>,
    /// The groups past it, which show only if the session lacks it.
    held: Vec<Group>,
}

impl Revert {
    fn feed(&mut self, id: &str, items: Option<Vec<MediaItem>>, kept: &mut Vec<Group>) {
        if self.boundary.as_deref() == Some(id) {
            self.boundary = None;
            self.held = Vec::new();
        } else if items.as_ref().is_none_or(|items| !items.is_empty()) {
            let group = (id.to_owned(), items);
            if self.boundary.is_some() { self.held.push(group) } else { kept.push(group) }
        }
    }

    /// The page started at our boundary but did not copy the groups already held here.
    fn merge(&mut self, page: Self) {
        self.boundary = page.boundary;
        if self.boundary.is_some() {
            self.held.extend(page.held);
        } else {
            self.held = Vec::new();
        }
    }

    /// Every message was fed.
    fn end(&mut self, kept: &mut Vec<Group>) {
        if self.boundary.take().is_some() {
            kept.append(&mut self.held);
        }
    }
}

fn window_any<T>(
    messages: impl Iterator<Item = T> + Clone,
    boundary: Option<&str>,
    complete: bool,
    id: impl Fn(&T) -> &str,
    has_media: impl FnMut(T) -> bool,
) -> bool {
    let start = match boundary {
        Some(boundary) => match messages.clone().position(|message| id(&message) == boundary) {
            Some(at) => at + 1,
            None if complete => 0,
            None => return false,
        },
        None => 0,
    };
    messages.skip(start).any(has_media)
}


use std::hint::black_box;
use std::time::Instant;
fn make_user(id:&str, bytes:usize,count:usize,media:bool)->SessionMessageInfo {
 let files=(0..count).map(|i|PromptFileAttachment{data:PromptBase64("A".repeat(bytes)),mime:if media{"image/png"}else{"text/plain"}.into(),source:PromptFileSource::Inline(()),name:Some(format!("image-{i}.png")),description:None,mention:None}).collect();
 SessionMessageInfo::User(SessionMessageUser{id:Id(id.into()),files:Some(files)})
}
fn make_tool(id:&str,bytes:usize,count:usize,media:bool)->SessionMessageInfo{
 let state=(0..count).map(|i|ToolContent::File(ToolFileContent{uri:format!("data:image/png;base64,{}","A".repeat(bytes)),mime:if media{"image/png"}else{"text/plain"}.into(),name:Some(Some(format!("item-{i}.png")))})).collect();
 SessionMessageInfo::Assistant(Assistant{id:Id(id.into()),content:vec![SessionMessageAssistantContentItem::Tool(SessionMessageAssistantTool{id:"tool".into(),state})]})
}
fn old_route(rows:&[SessionMessageInfo], boundary:Option<&str>,complete:bool)->bool{
 let mut revert=Revert{boundary:boundary.map(str::to_owned),held:Vec::new()};
 let mut kept=Vec::new();
 for message in rows{
  revert.feed(message.id(),Some(message_media(message,None,false)),&mut kept);
  if kept.len()==1 {break}
 }
 if complete {revert.end(&mut kept)}
 !black_box(kept).is_empty()
}
fn new_route(rows:&[SessionMessageInfo],boundary:Option<&str>,complete:bool)->bool{
 window_any(rows.iter(),boundary,complete,|row|row.id(),|row|message_has_media(row,None,false))
}
fn peak()->u64{std::fs::read_to_string("/proc/self/status").unwrap().lines().find_map(|l|l.strip_prefix("VmHWM:")).unwrap().split_whitespace().next().unwrap().parse().unwrap()}
fn ticks()->u64{let stat=std::fs::read_to_string("/proc/thread-self/stat").unwrap();stat[stat.rfind(')').unwrap()+2..].split_whitespace().skip(11).take(2).map(|t|t.parse::<u64>().unwrap()).sum()}
fn main(){
 let a:Vec<_>=std::env::args().collect();let mode=&a[1];let kind=&a[2];let bytes:usize=a[3].parse().unwrap();let files:usize=a[4].parse().unwrap();let repeat:usize=a[5].parse().unwrap();
 let make=if kind=="tool"{make_tool}else{make_user};
 let rows=if kind=="staged"{vec![make("new",bytes,files,true),make("boundary",bytes,files,true),make("old",bytes,files,false)]}
  else if kind=="missing"{vec![make("new",bytes,files,true),make("old",bytes,files,true)]}
  else if kind=="none"{(0..12).map(|i|make(&i.to_string(),bytes,files,false)).collect()}
  else{vec![make("first",bytes,files,true)]};
 let boundary=match kind.as_str(){"staged"=>Some("boundary"),"missing"=>Some("absent"),_=>None};
 let complete=kind!="missing";
 let want=!matches!(kind.as_str(),"staged"|"missing"|"none");
 let prior=peak();let cpu=ticks();let start=Instant::now();let mut checksum=0;
 for _ in 0..repeat {
   let yes=if mode=="old"{old_route(black_box(&rows),boundary,complete)}else{new_route(black_box(&rows),boundary,complete)};
   assert_eq!(yes,want);checksum+=usize::from(yes);
 }
 println!("{mode} {kind} {bytes} {files} {repeat} ns={:.0} cpu_ticks={} peak={} initial={} checksum={checksum}",start.elapsed().as_nanos() as f64/repeat as f64,ticks()-cpu,peak(),prior);
}
#[test]fn parity(){
 let ids=["new","dup","boundary","dup","old"];
 for mask in 0..32{for hidden in 0..32{
   let rows=ids.iter().enumerate().filter(|(i,_)|hidden&(1<<i)==0).map(|(i,id)|if i%2==0{make_user(id,32,2,mask&(1<<i)!=0)}else{make_tool(id,32,2,mask&(1<<i)!=0)}).collect::<Vec<_>>();
   for boundary in [None,Some("new"),Some("dup"),Some("boundary"),Some("old"),Some("missing")]{for complete in [false,true]{assert_eq!(old_route(&rows,boundary,complete),new_route(&rows,boundary,complete));}}
 }}
}
