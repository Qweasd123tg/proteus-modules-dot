#![allow(dead_code,unused_imports)]
mod text{//! Borrowed tool-content labels, with a shared join for transcript and detail views.

use std::borrow::Cow;

use opencode_api::generated::ToolContent;

#[derive(Clone, Copy)]
pub(crate) enum Files {
    Label,
    Omit,
}

pub(super) fn parts(content: &[ToolContent], files: Files) -> impl DoubleEndedIterator<Item = &str> + Clone {
    content.iter().filter_map(move |item| match item {
        ToolContent::Text(text) => Some(text.text.as_str()),
        ToolContent::File(file) if matches!(files, Files::Label) => {
            Some(file.name.as_ref().and_then(Option::as_deref).unwrap_or(&file.uri))
        }
        _ => None,
    })
}

/// Compares the same delimiters and contents as `joined`, without owning the result.
pub(super) fn joined_is<'a>(parts: impl Iterator<Item = &'a str>, mut shown: &str) -> bool {
    parts.enumerate().all(|(index, text)| {
        let next = if index == 0 { Some(shown) } else { shown.strip_prefix('\n') };
        next.and_then(|next| next.strip_prefix(text)).inspect(|rest| shown = rest).is_some()
    }) && shown.is_empty()
}

/// Compare a joined display snapshot by its borrowed inputs.
pub(crate) fn matches_join(content: &[ToolContent], files: Files, shown: &str) -> bool {
    joined_is(parts(content, files), shown)
}

pub(crate) fn joined(content: &[ToolContent], files: Files) -> Cow<'_, str> {
    let mut parts = parts(content, files);
    let Some(first) = parts.next() else { return Cow::Owned(String::new()) };
    let Some(second) = parts.next() else { return Cow::Borrowed(first) };
    // Keep the capacity exact without staging a growing vector of references.
    let bytes = first.len() + second.len() + 1 + parts.clone().map(|part| part.len() + 1).sum::<usize>();
    let mut out = String::with_capacity(bytes);
    out.push_str(first);
    for part in std::iter::once(second).chain(parts) {
        out.push('\n');
        out.push_str(part);
    }
    Cow::Owned(out)
}
}
mod terminal{//! Plain-text conversion at terminal input and output boundaries.
use std::borrow::Cow;

use memchr::memchr2_iter;
use opentui::input::strip_ansi_sequences;

// Avoid a second whole paste buffer when the existing allocation is already exact.
const MIN_REUSED_PASTE_BYTES: usize = 32 * 1024;

/// Normalize CRLF and lone CR without copying borrowed input before writing the normalized text.
pub(crate) fn unix_lines<'a>(text: impl Into<Cow<'a, str>>) -> String {
    let text = text.into();
    let Some((first, rest)) = text.split_once('\r') else {
        return text.into_owned();
    };
    // The safe UTF-8 check of the reused bytes is cheap for ASCII; preserve the Unicode path.
    if matches!(&text, Cow::Owned(text)
        if text.len() >= MIN_REUSED_PASTE_BYTES && text.capacity() == text.len() && text.is_ascii())
    {
        let first = first.len();
        return unix_lines_owned(text.into_owned(), first);
    }
    let mut out = String::with_capacity(text.len());
    out.push_str(first);
    for piece in rest.split('\r') {
        out.push('\n');
        out.push_str(piece.strip_prefix('\n').unwrap_or(piece));
    }
    out
}

fn unix_lines_owned(text: String, first_cr: usize) -> String {
    let mut bytes = text.into_bytes();
    let (mut read, mut write) = (first_cr, first_cr);
    loop {
        bytes[write] = b'\n';
        write += 1;
        read += 1;
        if bytes.get(read) == Some(&b'\n') {
            read += 1;
        }
        let next = memchr::memchr(b'\r', &bytes[read..]).map_or(bytes.len(), |offset| read + offset);
        // A lone CR needs no shift. Once CRLF has shortened the prefix, move each remaining run down.
        if read != write {
            bytes.copy_within(read..next, write);
        }
        write += next - read;
        read = next;
        if read == bytes.len() {
            break;
        }
    }
    bytes.truncate(write);
    String::from_utf8(bytes).expect("normalizing ASCII line endings preserves UTF-8")
}

/// Strip terminal sequences, retaining the original storage when no sequence can start.
pub(crate) fn strip_ansi<'a>(text: impl Into<Cow<'a, str>>) -> Cow<'a, str> {
    let text = text.into();
    if has_ansi(&text) { Cow::Owned(strip_ansi_sequences(&text)) } else { text }
}

pub(crate) fn has_ansi(text: &str) -> bool {
    let bytes = text.as_bytes();
    // In valid UTF-8 every C1 sequence starter is encoded as C2 followed by one of these bytes.
    // Check only possible starters; the same OpenTUI parser still handles all escape forms.
    for (seen, at) in memchr2_iter(b'\x1b', 0xc2, bytes).enumerate() {
        if bytes[at] == b'\x1b' || matches!(bytes[at + 1], 0x90 | 0x98 | 0x9b | 0x9d..=0x9f) {
            return true;
        }
        // Dense non-controls such as non-breaking spaces and © make byte-by-byte
        // search resumptions expensive. The two-byte character just tested was not a starter.
        if seen == 15 {
            return ansi_in_dense_tail(&bytes[at + 2..]);
        }
    }
    false
}

#[inline]
fn ansi_start(lead: u8, following: u8) -> bool {
    let c1 = (following == 0x90) | (following == 0x98) | (following == 0x9b) | (following.wrapping_sub(0x9d) <= 2);
    (lead == b'\x1b') | ((lead == 0xc2) & c1)
}

/// Scan dense Unicode once, not once per control. Paired byte blocks overlap
/// by one offset so a UTF-8 starter at a block boundary is still detected.
fn ansi_in_dense_tail(bytes: &[u8]) -> bool {
    let Some((&last, leads)) = bytes.split_last() else { return false };
    let (leads, lead_tail) = leads.as_chunks::<64>();
    let (follows, follow_tail) = bytes[1..].as_chunks::<64>();
    for (leads, follows) in leads.iter().zip(follows) {
        if (0..64).fold(false, |found, i| found | ansi_start(leads[i], follows[i])) {
            return true;
        }
    }
    last == b'\x1b' || lead_tail.iter().zip(follow_tail).any(|(&lead, &follow)| ansi_start(lead, follow))
}

/// Remove terminal sequences before normalizing line endings. Plain owned text without CR passes through.
pub(crate) fn plain<'a>(text: impl Into<Cow<'a, str>>) -> String {
    unix_lines(strip_ansi(text))
}

}
mod old{
use std::borrow::Cow;
use std::cell::{RefCell,Cell};
use std::rc::Rc;
use opencode_api::generated::{SessionID,SessionMessageAssistantTool,SessionMessageAssistantToolState,ToolContent};
use opencode_ui::tool_info::ToolInput;
pub struct Props<'a> {message:&'a str,part:&'a SessionMessageAssistantTool,input:ToolInput<'a>,content:Option<Cow<'a,[ToolContent]>>}
impl<'a> Props<'a>{
 fn new(message:&'a str,part:&'a SessionMessageAssistantTool)->Self {
  let content=Some(opencode_ui::tool_info::tool_display_content(&part.state));
  Self{message,part,input:ToolInput::of(&part.state),content}
 }
 fn error(&self)->Option<&str>{match &self.part.state{SessionMessageAssistantToolState::Error(s)=>Some(&s.error.message),_=>None}}
    pub fn output(&self) -> Option<Cow<'_, str>> {
        Some(super::text::joined(self.content.as_deref()?, super::text::Files::Label))
    }

    /// Whether [`Self::output`] is `shown`, compared item by item without joining them.
    pub fn output_is(&self, shown: Option<&str>) -> bool {
        let (Some(content), Some(shown)) = (self.content.as_deref(), shown) else {
            return self.content.is_none() && shown.is_none();
        };
        super::text::joined_is(super::text::parts(content, super::text::Files::Label), shown)
    }

    /// Reusing a shown string saves a join only when there are multiple displayed parts. Check the tail first,
    /// so a changed suffix does not also compare the entire unchanged prefix before joining it.
    pub(super) fn joined_output_is(&self, shown: &str) -> bool {
        let Some(content) = self.content.as_deref() else { return false };
        let mut parts = super::text::parts(content, super::text::Files::Label);
        let Some(last) = parts.next_back() else { return false };
        let Some(lead_bytes) = shown.len().checked_sub(last.len()) else { return false };
        let mut prefix = parts.peekable();
        // A cleaned ANSI result is usually shorter than the raw join. Reject it without comparing any payload.
        prefix.peek().is_some()
            && prefix.clone().try_fold(lead_bytes, |left, part| left.checked_sub(part.len() + 1)) == Some(0)
            && shown
                .strip_suffix(last)
                .and_then(|text| text.strip_suffix('\n'))
                .is_some_and(|text| super::text::joined_is(prefix, text))
    }

}
struct Lookup;
impl Lookup { fn key(&self,message:&str)->Option<u32>{ (message=="message").then_some(8) } }
struct Data{ revision:Option<u64>}
impl Data{fn flushed_revision(&self)->Option<u64>{self.revision}}
struct Tui{data:Data}
struct Context<'a>{session:&'a SessionID,width:usize,text_append_message:Option<u32>,lookup:Lookup,tui:Tui}
impl Context<'_>{fn content_width(&self)->usize{self.width}}
struct Block{key:String,width:usize,part:&'static str,text:String,failed:bool}
use super::{terminal::strip_ansi,text};
// Visibility and equivalence are unchanged; keep an owned cleaned string
// from strip_ansi() intact until the mounted block takes it.
type CodeSection<'a> = (&'static str, Cow<'a, str>, bool);

fn code_sections<'a>(
    result: Cow<'a, str>,
    error: Cow<'a, str>,
    code: Cow<'a, str>,
    failed: bool,
) -> [Option<CodeSection<'a>>; 3] {
    let title = if code.is_empty() { "result" } else { "Вывод" };
    let visible = result.trim();
    let result_visible = !visible.is_empty();
    let error_visible = !error.trim().is_empty() && error.trim() != visible;
    let code_visible = !code.trim().is_empty() && code.trim() != visible;
    [
        result_visible.then_some((title, result, failed)),
        error_visible.then_some(("error", error, true)),
        code_visible.then_some(("JavaScript", code, false)),
    ]
}

fn compact_section(text: Cow<'_, str>) -> String {
    text.into_owned().into_boxed_str().into_string()
}


 pub struct Panel{blocks:RefCell<Vec<Rc<Block>>>}
 impl Panel {
 pub fn new()->Self{Self{blocks:RefCell::default()}}
     pub(super) fn show_tool(&self, width: usize, props: &Props<'_>, failed: bool, code: Option<&str>) {
        let key = &props.part.id;
        let reused = self
            .blocks
            .borrow()
            .first()
            .filter(|block| {
                block.key == *key && matches!(block.part, "result" | "Вывод") && props.joined_output_is(block.text.as_str())
            })
            .cloned();
        // If the exact raw bytes already match the block, they can go through the same cleaning and section
        // checks borrowed. Otherwise join the original parts first, including any ANSI sequence spanning them.
        let raw = reused
            .as_ref()
            .map_or_else(|| props.output().unwrap_or_default(), |block| Cow::Borrowed(block.text.as_str()));
        self.show_code(key, width, raw, props.error(), failed, code);
    }


 fn show_code(&self,key:&str,width:usize,result:Cow<'_,str>,error:Option<&str>,failed:bool,code:Option<&str>) {
 
         let result = strip_ansi(result);
        let error = strip_ansi(error.unwrap_or_default());
        let code = strip_ansi(code.unwrap_or_default());
        let sections = code_sections(result, error, code, failed);
        let width = width.saturating_sub(8).max(1);
        let matches = {
            let blocks = self.blocks.borrow();
            let matches = sections.each_ref().map(|section| {
                let (part, text, failed) = section.as_ref()?;
                blocks.iter().position(|block| {
                    (block.key.as_str(), block.width, block.part, block.text.as_str(), block.failed)
                        == (key, width, *part, text.as_ref(), *failed)
                })
            });
            if matches.iter().flatten().copied().eq(0..blocks.len())
                && sections.iter().flatten().count() == blocks.len()
            {
                return;
            }
            matches
        };

 // Real Panel retains matched sections and constructs only unmatched UI blocks.
 // Here exercise exact raw selection, cleaning and section comparisons; no native widgets.
 let mut previous:Vec<_>=self.blocks.take().into_iter().map(Some).collect();
 let blocks=sections.into_iter().zip(matches).filter_map(|(section,matched)| {
 let (part,text,failed)=section?;
 Some(matched.and_then(|i|previous[i].take()).unwrap_or_else(||Rc::new(Block{key:key.into(),width,part,text:compact_section(text),failed})))
 }).collect();
 self.blocks.replace(blocks);
 }
 pub fn update(&self,session:&SessionID,revision:Option<u64>,hint:bool,part:&SessionMessageAssistantTool,width:usize,failed:bool,code_mode:bool){
 let ctx=Context{session,width,text_append_message:hint.then_some(8),lookup:Lookup,tui:Tui{data:Data{revision}}};
 let props=Props::new("message",part);
 let cx=&ctx;let props=&props;
 self.show_tool(cx.width,props,failed,code_mode.then(||props.input.get("code").str()).flatten());
 }
 pub fn snapshot(&self)->Vec<(&'static str,String,bool,usize)>{self.blocks.borrow().iter().map(|b|(b.part,b.text.clone(),b.failed,b.width)).collect()}
 }
 }
mod new{
use std::borrow::Cow;
use std::cell::{RefCell,Cell};
use std::rc::Rc;
use opencode_api::generated::{SessionID,SessionMessageAssistantTool,SessionMessageAssistantToolState,ToolContent};
use opencode_ui::tool_info::ToolInput;
pub struct Props<'a> {message:&'a str,part:&'a SessionMessageAssistantTool,input:ToolInput<'a>,content:Option<Cow<'a,[ToolContent]>>}
impl<'a> Props<'a>{
 fn new(message:&'a str,part:&'a SessionMessageAssistantTool)->Self {
  let content=Some(opencode_ui::tool_info::tool_display_content(&part.state));
  Self{message,part,input:ToolInput::of(&part.state),content}
 }
 fn error(&self)->Option<&str>{match &self.part.state{SessionMessageAssistantToolState::Error(s)=>Some(&s.error.message),_=>None}}
    pub fn output(&self) -> Option<Cow<'_, str>> {
        Some(super::text::joined(self.content.as_deref()?, super::text::Files::Label))
    }

    /// Whether [`Self::output`] is `shown`, compared item by item without joining them.
    pub fn output_is(&self, shown: Option<&str>) -> bool {
        let (Some(content), Some(shown)) = (self.content.as_deref(), shown) else {
            return self.content.is_none() && shown.is_none();
        };
        super::text::joined_is(super::text::parts(content, super::text::Files::Label), shown)
    }

    /// Reusing a shown string saves a join only when there are multiple displayed parts. Check the tail first,
    /// so a changed suffix does not also compare the entire unchanged prefix before joining it.
    pub(super) fn joined_output_is(&self, shown: &str) -> bool {
        let Some(content) = self.content.as_deref() else { return false };
        let mut parts = super::text::parts(content, super::text::Files::Label);
        let Some(last) = parts.next_back() else { return false };
        let Some(lead_bytes) = shown.len().checked_sub(last.len()) else { return false };
        let mut prefix = parts.peekable();
        // A cleaned ANSI result is usually shorter than the raw join. Reject it without comparing any payload.
        prefix.peek().is_some()
            && prefix.clone().try_fold(lead_bytes, |left, part| left.checked_sub(part.len() + 1)) == Some(0)
            && shown
                .strip_suffix(last)
                .and_then(|text| text.strip_suffix('\n'))
                .is_some_and(|text| super::text::joined_is(prefix, text))
    }

}
struct Lookup;
impl Lookup { fn key(&self,message:&str)->Option<u32>{ (message=="message").then_some(8) } }
struct Data{ revision:Option<u64>}
impl Data{fn flushed_revision(&self)->Option<u64>{self.revision}}
struct Tui{data:Data}
struct Context<'a>{session:&'a SessionID,width:usize,text_append_message:Option<u32>,lookup:Lookup,tui:Tui}
impl Context<'_>{fn content_width(&self)->usize{self.width}}
struct Block{key:String,width:usize,part:&'static str,text:String,failed:bool}
use super::{terminal::strip_ansi,text};
// Visibility and equivalence are unchanged; keep an owned cleaned string
// from strip_ansi() intact until the mounted block takes it.
type CodeSection<'a> = (&'static str, Cow<'a, str>, bool);

fn code_sections<'a>(
    result: Cow<'a, str>,
    error: Cow<'a, str>,
    code: Cow<'a, str>,
    failed: bool,
) -> [Option<CodeSection<'a>>; 3] {
    let title = if code.is_empty() { "result" } else { "Вывод" };
    let visible = result.trim();
    let result_visible = !visible.is_empty();
    let error_visible = !error.trim().is_empty() && error.trim() != visible;
    let code_visible = !code.trim().is_empty() && code.trim() != visible;
    [
        result_visible.then_some((title, result, failed)),
        error_visible.then_some(("error", error, true)),
        code_visible.then_some(("JavaScript", code, false)),
    ]
}

fn compact_section(text: Cow<'_, str>) -> String {
    text.into_owned().into_boxed_str().into_string()
}

/// A content projection last shown by `show_tool`. A tool's text is not
/// duplicated to make this certificate. Only large mounted results need it.
struct ToolProjection {
    revision: u64,
    session: SessionID,
    message: String,
    tool: String,
    width: usize,
    failed: bool,
    code_mode: bool,
}

impl ToolProjection {
    fn same_source(
        &self,
        session: &SessionID,
        message: &str,
        tool: &str,
        width: usize,
        failed: bool,
        code_mode: bool,
    ) -> bool {
        &self.session == session
            && self.message == message
            && self.tool == tool
            && self.width == width
            && self.failed == failed
            && self.code_mode == code_mode
    }

    fn adjacent(&self, revision: Option<u64>) -> bool {
        revision.is_some() && self.revision.checked_add(1) == revision
    }
}

#[test]
fn tool_projection_requires_exact_source_and_adjacent_revision() {
    let session = SessionID("one".into());
    let mut projected = ToolProjection {
        revision: 11,
        session: session.clone(),
        message: "message".into(),
        tool: "tool".into(),
        width: 90,
        failed: false,
        code_mode: true,
    };
    assert!(projected.same_source(&session, "message", "tool", 90, false, true));
    assert!(!projected.same_source(&SessionID("two".into()), "message", "tool", 90, false, true));
    assert!(!projected.same_source(&session, "other", "tool", 90, false, true));
    assert!(!projected.same_source(&session, "message", "other", 90, false, true));
    assert!(!projected.same_source(&session, "message", "tool", 91, false, true));
    assert!(!projected.same_source(&session, "message", "tool", 90, true, true));
    assert!(!projected.same_source(&session, "message", "tool", 90, false, false));
    for revision in [None, Some(10), Some(11), Some(13)] {
        assert!(!projected.adjacent(revision));
    }
    assert!(projected.adjacent(Some(12)));
    projected.revision = u64::MAX;
    assert!(!projected.adjacent(None));
    assert!(!projected.adjacent(Some(0)));
}


 pub struct Panel{blocks:RefCell<Vec<Rc<Block>>>,tool_projection:Cell<Option<Box<ToolProjection>>>}
 impl Panel {
 pub fn new()->Self{Self{blocks:RefCell::default(),tool_projection:Cell::new(None)}}
     pub(super) fn show_tool(&self, cx: &Context<'_>, props: &Props<'_>, failed: bool, code_mode: bool) {
        let key = &props.part.id;
        let width = cx.content_width();
        let mut previous = self.tool_projection.take();
        // Only the certified text append of this same message can skip reading
        // the tool's static result. A gap, refit, direct show, source change or
        // new panel always follows the normal projection/cleaning route.
        if let Some(projection) = previous.as_mut()
            && cx.text_append_message.is_some()
            && cx.lookup.key(props.message) == cx.text_append_message
            && projection.same_source(cx.session, props.message, key, width, failed, code_mode)
        {
            let revision = cx.tui.data.flushed_revision();
            if projection.adjacent(revision) {
                projection.revision = revision.expect("checked adjacent source revision");
                self.tool_projection.set(previous);
                return;
            }
        }
        let code = code_mode.then(|| props.input.get("code").str()).flatten();
        let reused = self
            .blocks
            .borrow()
            .first()
            .filter(|block| {
                block.key == *key
                    && matches!(block.part, "result" | "Вывод")
                    && props.joined_output_is(block.text.as_str())
            })
            .cloned();
        // If the exact raw bytes already match the block, they can go through the same cleaning and section
        // checks borrowed. Otherwise join the original parts first, including any ANSI sequence spanning them.
        let raw = reused
            .as_ref()
            .map_or_else(|| props.output().unwrap_or_default(), |block| Cow::Borrowed(block.text.as_str()));
        self.show_code(key, width, raw, props.error(), failed, code);
        if self.blocks.borrow().iter().any(|block| block.text.len() >= 64 * 1024)
            && let Some(revision) = cx.tui.data.flushed_revision()
        {
            let mut projection = previous
                .filter(|old| old.same_source(cx.session, props.message, key, width, failed, code_mode))
                .unwrap_or_else(|| {
                    Box::new(ToolProjection {
                        revision,
                        session: cx.session.clone(),
                        message: props.message.to_owned(),
                        tool: key.clone(),
                        width,
                        failed,
                        code_mode,
                    })
                });
            projection.revision = revision;
            self.tool_projection.set(Some(projection));
        }
    }


 fn show_code(&self,key:&str,width:usize,result:Cow<'_,str>,error:Option<&str>,failed:bool,code:Option<&str>) {
 self.tool_projection.take();
         let result = strip_ansi(result);
        let error = strip_ansi(error.unwrap_or_default());
        let code = strip_ansi(code.unwrap_or_default());
        let sections = code_sections(result, error, code, failed);
        let width = width.saturating_sub(8).max(1);
        let matches = {
            let blocks = self.blocks.borrow();
            let matches = sections.each_ref().map(|section| {
                let (part, text, failed) = section.as_ref()?;
                blocks.iter().position(|block| {
                    (block.key.as_str(), block.width, block.part, block.text.as_str(), block.failed)
                        == (key, width, *part, text.as_ref(), *failed)
                })
            });
            if matches.iter().flatten().copied().eq(0..blocks.len())
                && sections.iter().flatten().count() == blocks.len()
            {
                return;
            }
            matches
        };

 // Real Panel retains matched sections and constructs only unmatched UI blocks.
 // Here exercise exact raw selection, cleaning and section comparisons; no native widgets.
 let mut previous:Vec<_>=self.blocks.take().into_iter().map(Some).collect();
 let blocks=sections.into_iter().zip(matches).filter_map(|(section,matched)| {
 let (part,text,failed)=section?;
 Some(matched.and_then(|i|previous[i].take()).unwrap_or_else(||Rc::new(Block{key:key.into(),width,part,text:compact_section(text),failed})))
 }).collect();
 self.blocks.replace(blocks);
 }
 pub fn update(&self,session:&SessionID,revision:Option<u64>,hint:bool,part:&SessionMessageAssistantTool,width:usize,failed:bool,code_mode:bool){
 let ctx=Context{session,width,text_append_message:hint.then_some(8),lookup:Lookup,tui:Tui{data:Data{revision}}};
 let props=Props::new("message",part);
 let cx=&ctx;let props=&props;
 self.show_tool(cx,props,failed,code_mode);
 }
 pub fn snapshot(&self)->Vec<(&'static str,String,bool,usize)>{self.blocks.borrow().iter().map(|b|(b.part,b.text.clone(),b.failed,b.width)).collect()}
 }
 }
use opencode_api::generated::{SessionID,SessionMessageAssistantTool};
use serde_json::json;
fn tool(text:&[String], id:&str, code:Option<&str>)->SessionMessageAssistantTool{
 let input=code.map_or_else(||json!({}),|c|json!({"code":c}));
 let content:Vec<_>=text.iter().map(|text| json!({"type":"text","text":text})).collect();
 serde_json::from_value(json!({"type":"tool","id":id,"name":"test","state":{"status":"completed","input":input,"content":content,"metadata":{}},"time":{"created":1,"ran":1,"completed":2}})).unwrap()
}
fn payload(size:usize,mode:&str,parts:usize)->Vec<String>{
 let line=match mode{
 "ansi"=> "\x1b[31merror line\x1b[0m β\n",
 "osc"=> "\x1b]8;;https://example.test\x07label\x1b]8;;\x07 β\n",
 _=>"plain output line β\n"};
 (0..parts).map(|_|line.repeat((size/parts).div_ceil(line.len()))).collect()
}
#[test]fn static_source_projection_and_fallback_equivalence(){
 let session=SessionID("session".into());let other=SessionID("other".into());
 let old=old::Panel::new();let new=new::Panel::new();
 let data=payload(1<<19,"ansi",4);let a=tool(&data,"c",Some("const a = 1;"));
 let mut changed=data.clone();changed[2].push_str("last");let b=tool(&changed,"c",Some("const a = 1;"));
 let c=tool(&data,"other",None);
 for (rev,hint,tool,sess,width,failed,code_mode) in [
 (Some(0),false,&a,&session,80,false,true),
 (Some(1),true,&a,&session,80,false,true),
 (Some(2),true,&a,&session,80,false,true),
 (Some(4),true,&b,&session,80,false,true),
 (Some(5),false,&b,&session,70,false,true),
 (Some(6),true,&b,&session,70,true,true),
 (Some(7),true,&c,&session,70,false,false),
 (Some(8),true,&a,&other,70,false,true),
 (None,true,&b,&session,80,false,true),
 (Some(9),true,&a,&other,70,false,true),
 ] {
 old.update(sess,rev,hint,tool,width,failed,code_mode);
 new.update(sess,rev,hint,tool,width,failed,code_mode);
 assert_eq!(old.snapshot(),new.snapshot());
 }
}
fn main(){
 let args:Vec<_>=std::env::args().collect();let mode=&args[1];let size=args[2].parse().unwrap();let kind=&args[3];let parts=args[4].parse().unwrap();let loops:usize=args[5].parse().unwrap();let scenario=&args[6];
 let session=SessionID("session".into());let data=payload(size,kind,parts);let a=tool(&data,"c",None);
 let mut changed=data.clone();changed[0].push('z');let b=tool(&changed,"c",None);
 let ns=if mode=="old"{
 let panel=old::Panel::new();panel.update(&session,Some(0),false,&a,80,false,false);
 let t=std::time::Instant::now();
 for i in 1..=loops{let tool=if scenario=="changed"&&i%2==1{&b}else{&a}; let rev=if scenario=="gap"{i as u64*2}else{i as u64};panel.update(&session,Some(rev),scenario=="stable"||scenario=="gap",tool,80,false,false);}
 let ns=t.elapsed().as_nanos(); std::hint::black_box(panel.snapshot());ns
 } else{
 let panel=new::Panel::new();panel.update(&session,Some(0),false,&a,80,false,false);
 let t=std::time::Instant::now();
 for i in 1..=loops{let tool=if scenario=="changed"&&i%2==1{&b}else{&a}; let rev=if scenario=="gap"{i as u64*2}else{i as u64};panel.update(&session,Some(rev),scenario=="stable"||scenario=="gap",tool,80,false,false);}
 let ns=t.elapsed().as_nanos(); std::hint::black_box(panel.snapshot());ns
 };
 println!("{ns}");
}
