#![allow(dead_code, unused_imports)]
mod old {
use std::rc::{Rc, Weak};
use std::sync::Arc;
use opencode_api::generated::{SessionMessageAssistantTool, SessionMessageAssistantToolState};
use opencode_ui::tool_info::ToolInput;
use opencode_ui::locale::duration;
use opencode_ui::theme::Theme;
use opentui::syntax::SyntaxTheme;
use opentui::input::strip_ansi_sequences;
use opentui::prelude::*;
use serde_json::{Value,json};
use text::Files;
use opencode_ui::dialog::DIALOG_INSET;
mod text {//! Borrowed tool-content labels, with a shared join for transcript and detail views.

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
#[derive(Clone)]
struct Shown {
    title: String,
    /// The body's heading and language.
    label: &'static str,
    filetype: Option<&'static str>,
    code: Option<Rc<String>>,
    text: Option<String>,
    /// The output split into its JSON result and the warnings and logs after it.
    highlighted: Option<(String, Option<std::ops::Range<usize>>)>,
    failed: bool,
    completed: bool,
    status: String,
}

impl Shown {
    fn new(snapshot: &Snapshot) -> Self {
        let text = snapshot.cleaned_output();
        let (status, failed, completed) = snapshot.phase.caption();
        Self {
            title: "execute".to_owned(),
            label: "Code",
            filetype: Some("typescript"),
            highlighted: text.as_deref().and_then(highlighted),
            code: snapshot.code.clone(),
            text,
            failed,
            completed,
            status,
        }
    }

    fn highlighted_output(&self) -> Option<(&str, Option<&str>)> {
        let (json, tail) = self.highlighted.as_ref()?;
        let tail = tail.as_ref().and_then(|range| self.text.as_deref()?.get(range.clone()));
        Some((json.as_str(), tail))
    }

    fn digits(&self) -> usize {
        let lines = |text: Option<&str>| text.map_or(0, |text| memchr::memchr_iter(b'\n', text.as_bytes()).count() + 1);
        let longest = lines(self.code.as_deref().map(String::as_str))
            .max(lines(self.highlighted.as_ref().map(|(json, _)| json.as_str())))
            .max(1);
        longest.ilog10() as usize + 1
    }

    /// The scroll box's capped viewport height, not the entire scrollable content.
    fn height(&self, width: usize, digits: usize, cap: usize) -> usize {
        let code_width = width.saturating_sub(digits + 1).max(1);
        let mut height = 5.min(cap);
        let mut add = |text, width, min| {
            let room = cap - height;
            if room != 0 {
                height += wrapped_rows(text, width, room).max(min);
            }
        };
        add(self.code.as_deref().map(String::as_str), code_width, 1);
        match self.highlighted_output() {
            Some((json, rest)) => {
                add(Some(json), code_width, 0);
                add(rest, code_width, 0);
            }
            None => add(self.text.as_deref(), width, 1),
        }
        height
    }
}

fn tool_code(state: &SessionMessageAssistantToolState) -> Option<&str> {
    ToolInput::of(state).get("code").non_empty()
}

/// Exactly the data the Execute dialog uses. Nested calls, inputs other than code, file
/// attachments and change metadata stay in the transcript instead of being cloned into the dialog.
pub(crate) struct Snapshot {
    code: Option<Rc<String>>,
    output: Option<String>,
    phase: Phase,
}

impl Snapshot {
    pub(crate) fn capture(part: &SessionMessageAssistantTool) -> Self {
        Self::project(&part.state, Phase::of(part))
    }

    fn project(state: &SessionMessageAssistantToolState, phase: Phase) -> Self {
        let output = match state {
            SessionMessageAssistantToolState::Error(state) => Some(state.error.message.clone()),
            SessionMessageAssistantToolState::Completed(state) => {
                Some(text::joined(&state.content, Files::Omit).into_owned())
            }
            _ => None,
        };
        Self { code: tool_code(state).map(|code| Rc::new(code.to_owned())), output, phase }
    }

    fn matches(&self, state: &SessionMessageAssistantToolState, phase: Phase) -> bool {
        self.phase == phase
            && self.code.as_deref().map(String::as_str) == tool_code(state)
            && match state {
                SessionMessageAssistantToolState::Error(state) => {
                    self.output.as_deref() == Some(state.error.message.as_str())
                }
                SessionMessageAssistantToolState::Completed(state) => {
                    self.output.as_deref().is_some_and(|shown| text::matches_join(&state.content, Files::Omit, shown))
                }
                _ => self.output.is_none(),
            }
    }

    fn cleaned_output(&self) -> Option<String> {
        let raw = self.output.as_deref()?;
        let raw = if matches!(self.phase, Phase::Finished { completed: true, .. }) { raw.trim() } else { raw };
        Some(strip_ansi_sequences(raw)).filter(|text| !text.is_empty())
    }
}

#[derive(Clone, Copy, PartialEq)]
enum Phase {
    Receiving,
    Running { failed: bool },
    Finished { failed: bool, completed: bool, took_ms: Option<f64> },
}

impl Phase {
    fn of(part: &SessionMessageAssistantTool) -> Self {
        use SessionMessageAssistantToolState::*;
        let (failed, completed) = match &part.state {
            Streaming(_) => return Self::Receiving,
            Running(state) => return Self::Running { failed: state.metadata.get("error") == Some(&Value::Bool(true)) },
            Error(_) => (true, false),
            Completed(state) => {
                (state.metadata.as_ref().and_then(|data| data.get("error")) == Some(&Value::Bool(true)), true)
            }
            Unknown(state) => {
                let failed = state
                    .get("status")
                    .and(state.get("metadata"))
                    .and_then(Value::as_object)
                    .and_then(|data| data.get("error"))
                    == Some(&Value::Bool(true));
                (failed, false)
            }
        };
        let took_ms =
            part.time.completed.filter(|&end| end != 0.0).map(|end| end - part.time.ran.unwrap_or(part.time.created));
        Self::Finished { failed, completed, took_ms }
    }

    fn caption(self) -> (String, bool, bool) {
        match self {
            Self::Receiving => ("Receiving code…".to_owned(), false, false),
            Self::Running { failed } => ("Running".to_owned(), failed, false),
            Self::Finished { failed, completed, took_ms } => {
                let prefix = if failed { "Failed" } else { "Completed" };
                let status = took_ms.map_or_else(|| prefix.to_owned(), |ms| format!("{prefix} · {}", duration(ms)));
                (status, failed, completed)
            }
        }
    }
}

fn content(app: &App, theme: &Theme, syntax: &Arc<SyntaxTheme>, shown: &Shown, width: usize, digits: usize) -> View {
    let code_width = width.saturating_sub(digits + 1).max(1);
    let heading = |label: &str| Text::new(app, label).fg(theme.text.muted).bold();
    let code = View::new(app).column().child(&heading(shown.label));
    match (&shown.code, shown.filetype) {
        (Some(value), Some(filetype)) => {
            code.add(&guttered(app, theme, syntax, value.as_str(), filetype, digits, code_width))
        }
        (Some(value), None) => {
            code.add(&Text::new(app, value.as_str().to_owned()).fg(theme.text.base).wrap(WrapMode::Word))
        }
        (None, _) => code.add(&Text::new(app, "Waiting for code…").fg(theme.text.muted)),
    };
    let output = View::new(app).column().child(&heading("Output"));
    let text_fg = if shown.failed { theme.text.feedback.error.base } else { theme.text.base };
    match shown.highlighted_output() {
        Some((json, rest)) => {
            output.add(&guttered(app, theme, syntax, json, "json", digits, code_width));
            if let Some(rest) = rest {
                output.add(
                    &View::new(app)
                        .padding_edge(Edge::Left, (digits + 1) as u32)
                        .child(&Text::new(app, rest.to_owned()).fg(text_fg).wrap(WrapMode::Word)),
                );
            }
        }
        None => {
            let (text, fg) = match &shown.text {
                Some(text) => (text.clone(), text_fg),
                None if shown.completed => ("No output".to_owned(), theme.text.muted),
                None => ("Waiting for output…".to_owned(), theme.text.muted),
            };
            output.add(&Text::new(app, text).fg(fg).wrap(WrapMode::Word));
        }
    }
    View::new(app).column().gap(1).padding_x(DIALOG_INSET).padding_y(1).child(&code).child(&output)
}

/// `GutteredCode`: highlighted code, wrapped by character, after one left-aligned gutter of line numbers
/// that leaves continuation rows unnumbered.
pub(crate) fn guttered(
    app: &App,
    theme: &Theme,
    syntax: &Arc<SyntaxTheme>,
    content: &str,
    filetype: &str,
    digits: usize,
    width: usize,
) -> View {
    let gutter = gutter_text(content, digits, width);
    let code = opencode_ui::code::view(app, theme, syntax, Some(filetype), content)
        .wrap(WrapMode::Char)
        .grow(1.0)
        .shrink(1.0)
        .min_width(0);
    View::new(app)
        .row()
        .gap(1)
        .width(Length::Percent(100.0))
        .child(&Text::new(app, gutter).fg(theme.text.muted).shrink(0.0).width(digits as u32))
        .child(&code)
}

fn gutter_text(content: &str, digits: usize, width: usize) -> String {
    use std::fmt::Write as _;

    let blank = " ".repeat(digits);
    let mut gutter = String::new();
    for (index, line) in content.split('\n').enumerate() {
        if index != 0 {
            gutter.push('\n');
        }
        let number = index + 1;
        // Keep incremental padding for wide columns, so a large single push
        // does not change how the gutter buffer grows.
        if digits > 8 {
            let _ = write!(gutter, "{number:<digits$}");
        } else {
            append_gutter_number(&mut gutter, number, &blank);
        }
        let continuation = line.chars().count().div_ceil(width).max(1) - 1;
        for _ in 0..continuation {
            gutter.push('\n');
            gutter.push_str(&blank);
        }
    }
    gutter
}

/// Write a decimal line number, then pad from the existing blank continuation row.
fn append_gutter_number(gutter: &mut String, mut number: usize, blank: &str) {
    let mut digits = [0; usize::MAX.ilog10() as usize + 1];
    let mut start = digits.len();
    loop {
        start -= 1;
        digits[start] = b'0' + (number % 10) as u8;
        number /= 10;
        if number == 0 {
            break;
        }
    }
    let number = std::str::from_utf8(&digits[start..]).expect("decimal digits are ASCII");
    gutter.push_str(number);
    gutter.push_str(&blank[..blank.len().saturating_sub(number.len())]);
}

/// `highlightedOutput` (`formatExecuteOutput`): a JSON result, indented because code mode returns it compact,
/// optionally followed by `Warnings:` and `Logs:` sections.
fn highlighted(text: &str) -> Option<(String, Option<std::ops::Range<usize>>)> {
    if !text.starts_with('{') && !text.starts_with('[') {
        return None;
    }
    let end = json_end(text);
    let json = serde_json::from_str::<Value>(&text[..end]).ok()?;
    let tail = text[end..].trim_start();
    let rest = tail.trim_end();
    let start = text.len() - tail.len();
    Some((opencode_local::jsonc::stringify_pretty(&json), (!rest.is_empty()).then_some(start..start + rest.len())))
}

fn json_end(text: &str) -> usize {
    // Code mode normally emits compact JSON. Both trailers start with a
    // newline; neither search needs to traverse the JSON before the first LF.
    let tail = if text.len() >= 256 {
        let Some(first) = text.find('\n') else { return text.len() };
        &text[first..]
    } else {
        text
    };
    let end =
        ["\n\nWarnings:\n", "\n\nLogs:\n"].iter().filter_map(|marker| tail.find(marker)).min().unwrap_or(tail.len());
    text.len() - tail.len() + end
}

fn wrapped_rows(text: Option<&str>, width: usize, cap: usize) -> usize {
    let Some(text) = text.filter(|text| !text.is_empty()) else { return 0 };
    let width = width.max(1);
    // A row fits at most `width` four-byte scalars, plus a newline.
    // Fewer than `cap` rows cannot hold this many bytes: the last row
    // has no newline separator.
    let bytes_per_row = width.saturating_mul(4).saturating_add(1);
    if text.len() >= bytes_per_row.saturating_mul(cap.saturating_sub(1)) {
        return cap;
    }
    let mut rows = 0;
    for line in text.split('\n') {
        let next = line.chars().count().div_ceil(width).max(1);
        if next >= cap - rows {
            return cap;
        }
        rows += next;
    }
    rows
}


pub struct Machine { snapshot: Snapshot }
impl Machine {
 pub fn new(part: &SessionMessageAssistantTool)->Self{ Self{ snapshot: Snapshot::capture(part) } }
 pub fn refresh(&mut self, part: &SessionMessageAssistantTool)->bool {
 let phase=Phase::of(part);
 if self.snapshot.matches(&part.state, phase) { return false; }
 self.snapshot=Snapshot::project(&part.state,phase); true
 }
 pub fn redraw(&mut self, app:&App, theme:&Theme, syntax:&Arc<SyntaxTheme>, scroll:&ScrollBox, width:usize, cap:usize) {
 let shown=Shown::new(&self.snapshot); let digits=shown.digits();
 scroll.height(shown.height(width,digits,cap) as u32);
 scroll.content_view().clear();
 scroll.content_view().add(&content(app,theme,syntax,&shown,width,digits));
 }
}

}
mod new {
use std::rc::{Rc, Weak};
use std::sync::Arc;
use opencode_api::generated::{SessionMessageAssistantTool, SessionMessageAssistantToolState};
use opencode_ui::tool_info::ToolInput;
use opencode_ui::locale::duration;
use opencode_ui::theme::Theme;
use opentui::syntax::SyntaxTheme;
use opentui::input::strip_ansi_sequences;
use opentui::prelude::*;
use serde_json::{Value,json};
use text::Files;
use opencode_ui::dialog::DIALOG_INSET;
mod text {//! Borrowed tool-content labels, with a shared join for transcript and detail views.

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
#[derive(Clone)]
struct Shown {
    title: String,
    /// The body's heading and language.
    label: &'static str,
    filetype: Option<&'static str>,
    code: Option<Rc<String>>,
    text: Option<String>,
    /// The output split into its JSON result and the warnings and logs after it.
    highlighted: Option<(String, Option<std::ops::Range<usize>>)>,
    failed: bool,
    completed: bool,
    status: String,
}

impl Shown {
    fn new(snapshot: &Snapshot) -> Self {
        let text = snapshot.cleaned_output();
        let (status, failed, completed) = snapshot.phase.caption();
        Self {
            title: "execute".to_owned(),
            label: "Code",
            filetype: Some("typescript"),
            highlighted: text.as_deref().and_then(highlighted),
            code: snapshot.code.clone(),
            text,
            failed,
            completed,
            status,
        }
    }

    fn highlighted_output(&self) -> Option<(&str, Option<&str>)> {
        let (json, tail) = self.highlighted.as_ref()?;
        let tail = tail.as_ref().and_then(|range| self.text.as_deref()?.get(range.clone()));
        Some((json.as_str(), tail))
    }

    fn digits(&self) -> usize {
        let lines = |text: Option<&str>| text.map_or(0, |text| memchr::memchr_iter(b'\n', text.as_bytes()).count() + 1);
        let longest = lines(self.code.as_deref().map(String::as_str))
            .max(lines(self.highlighted.as_ref().map(|(json, _)| json.as_str())))
            .max(1);
        longest.ilog10() as usize + 1
    }

    /// The scroll box's capped viewport height, not the entire scrollable content.
    fn height(&self, width: usize, digits: usize, cap: usize) -> usize {
        let code_width = width.saturating_sub(digits + 1).max(1);
        let mut height = 5.min(cap);
        let mut add = |text, width, min| {
            let room = cap - height;
            if room != 0 {
                height += wrapped_rows(text, width, room).max(min);
            }
        };
        add(self.code.as_deref().map(String::as_str), code_width, 1);
        match self.highlighted_output() {
            Some((json, rest)) => {
                add(Some(json), code_width, 0);
                add(rest, code_width, 0);
            }
            None => add(self.text.as_deref(), width, 1),
        }
        height
    }
}

fn tool_code(state: &SessionMessageAssistantToolState) -> Option<&str> {
    ToolInput::of(state).get("code").non_empty()
}

/// Exactly the data the Execute dialog uses. Nested calls, inputs other than code, file
/// attachments and change metadata stay in the transcript instead of being cloned into the dialog.
pub(crate) struct Snapshot {
    code: Option<Rc<String>>,
    output: Option<String>,
    phase: Phase,
}

impl Snapshot {
    pub(crate) fn capture(part: &SessionMessageAssistantTool) -> Self {
        Self::project(&part.state, Phase::of(part))
    }

    fn project(state: &SessionMessageAssistantToolState, phase: Phase) -> Self {
        Self { code: tool_code(state).map(|code| Rc::new(code.to_owned())), output: Self::output(state), phase }
    }

    fn output(state: &SessionMessageAssistantToolState) -> Option<String> {
        match state {
            SessionMessageAssistantToolState::Error(state) => Some(state.error.message.clone()),
            SessionMessageAssistantToolState::Completed(state) => {
                Some(text::joined(&state.content, Files::Omit).into_owned())
            }
            _ => None,
        }
    }

    /// A phase/output change does not replace the exact immutable code owner.
    fn refresh(&mut self, state: &SessionMessageAssistantToolState, phase: Phase) -> bool {
        let code = tool_code(state);
        let same_code = self.code.as_deref().map(String::as_str) == code;
        let same_output = match state {
            SessionMessageAssistantToolState::Error(state) => {
                self.output.as_deref() == Some(state.error.message.as_str())
            }
            SessionMessageAssistantToolState::Completed(state) => {
                self.output.as_deref().is_some_and(|shown| text::matches_join(&state.content, Files::Omit, shown))
            }
            _ => self.output.is_none(),
        };
        if self.phase == phase && same_code && same_output {
            return false;
        }
        if !same_code {
            self.code = code.map(|code| Rc::new(code.to_owned()));
        }
        if !same_output {
            self.output = Self::output(state);
        }
        self.phase = phase;
        true
    }

    fn cleaned_output(&self) -> Option<String> {
        let raw = self.output.as_deref()?;
        let raw = if matches!(self.phase, Phase::Finished { completed: true, .. }) { raw.trim() } else { raw };
        Some(strip_ansi_sequences(raw)).filter(|text| !text.is_empty())
    }
}

#[derive(Clone, Copy, PartialEq)]
enum Phase {
    Receiving,
    Running { failed: bool },
    Finished { failed: bool, completed: bool, took_ms: Option<f64> },
}

impl Phase {
    fn of(part: &SessionMessageAssistantTool) -> Self {
        use SessionMessageAssistantToolState::*;
        let (failed, completed) = match &part.state {
            Streaming(_) => return Self::Receiving,
            Running(state) => return Self::Running { failed: state.metadata.get("error") == Some(&Value::Bool(true)) },
            Error(_) => (true, false),
            Completed(state) => {
                (state.metadata.as_ref().and_then(|data| data.get("error")) == Some(&Value::Bool(true)), true)
            }
            Unknown(state) => {
                let failed = state
                    .get("status")
                    .and(state.get("metadata"))
                    .and_then(Value::as_object)
                    .and_then(|data| data.get("error"))
                    == Some(&Value::Bool(true));
                (failed, false)
            }
        };
        let took_ms =
            part.time.completed.filter(|&end| end != 0.0).map(|end| end - part.time.ran.unwrap_or(part.time.created));
        Self::Finished { failed, completed, took_ms }
    }

    fn caption(self) -> (String, bool, bool) {
        match self {
            Self::Receiving => ("Receiving code…".to_owned(), false, false),
            Self::Running { failed } => ("Running".to_owned(), failed, false),
            Self::Finished { failed, completed, took_ms } => {
                let prefix = if failed { "Failed" } else { "Completed" };
                let status = took_ms.map_or_else(|| prefix.to_owned(), |ms| format!("{prefix} · {}", duration(ms)));
                (status, failed, completed)
            }
        }
    }
}

/// The previous code pane belongs to this view build's page and syntax theme.
/// The weak String owner retains only the RC header when the code changes, not its buffer.
struct CodePane {
    source: Option<Weak<String>>,
    label: &'static str,
    filetype: Option<&'static str>,
    width: usize,
    digits: usize,
    view: View,
}

impl CodePane {
    fn matches(&self, shown: &Shown, width: usize, digits: usize) -> bool {
        self.width == width
            && self.digits == digits
            && self.label == shown.label
            && self.filetype == shown.filetype
            && match (&self.source, &shown.code) {
                (Some(old), Some(code)) => old.upgrade().is_some_and(|old| Rc::ptr_eq(&old, code)),
                (None, None) => true,
                _ => false,
            }
    }
}

fn code_pane(
    app: &App,
    theme: &Theme,
    syntax: &Arc<SyntaxTheme>,
    shown: &Shown,
    width: usize,
    digits: usize,
    previous: &mut Option<CodePane>,
) -> View {
    if let Some(pane) = previous.as_ref().filter(|pane| pane.matches(shown, width, digits)) {
        return pane.view.clone();
    }
    // The old pane has already been detached by the caller. Release its
    // widget handles before constructing a replacement.
    *previous = None;
    let code_width = width.saturating_sub(digits + 1).max(1);
    let code = View::new(app).column().child(&Text::new(app, shown.label).fg(theme.text.muted).bold());
    match (&shown.code, shown.filetype) {
        (Some(value), Some(filetype)) => {
            code.add(&guttered(app, theme, syntax, value.as_str(), filetype, digits, code_width))
        }
        (Some(value), None) => {
            code.add(&Text::new(app, value.as_str().to_owned()).fg(theme.text.base).wrap(WrapMode::Word))
        }
        (None, _) => code.add(&Text::new(app, "Waiting for code…").fg(theme.text.muted)),
    };
    *previous = Some(CodePane {
        source: shown.code.as_ref().map(Rc::downgrade),
        label: shown.label,
        filetype: shown.filetype,
        width,
        digits,
        view: code.clone(),
    });
    code
}

fn content(
    app: &App,
    theme: &Theme,
    syntax: &Arc<SyntaxTheme>,
    shown: &Shown,
    width: usize,
    digits: usize,
    previous_code: &mut Option<CodePane>,
) -> View {
    let code_width = width.saturating_sub(digits + 1).max(1);
    // The outer subtree is still removed from the scrollbox before every draw,
    // preserving its previous selection, focus and pointer-capture clearing.
    let code = code_pane(app, theme, syntax, shown, width, digits, previous_code);
    let heading = |label: &str| Text::new(app, label).fg(theme.text.muted).bold();
    let output = View::new(app).column().child(&heading("Output"));
    let text_fg = if shown.failed { theme.text.feedback.error.base } else { theme.text.base };
    match shown.highlighted_output() {
        Some((json, rest)) => {
            output.add(&guttered(app, theme, syntax, json, "json", digits, code_width));
            if let Some(rest) = rest {
                output.add(
                    &View::new(app)
                        .padding_edge(Edge::Left, (digits + 1) as u32)
                        .child(&Text::new(app, rest.to_owned()).fg(text_fg).wrap(WrapMode::Word)),
                );
            }
        }
        None => {
            let (text, fg) = match &shown.text {
                Some(text) => (text.clone(), text_fg),
                None if shown.completed => ("No output".to_owned(), theme.text.muted),
                None => ("Waiting for output…".to_owned(), theme.text.muted),
            };
            output.add(&Text::new(app, text).fg(fg).wrap(WrapMode::Word));
        }
    }
    View::new(app).column().gap(1).padding_x(DIALOG_INSET).padding_y(1).child(&code).child(&output)
}

/// `GutteredCode`: highlighted code, wrapped by character, after one left-aligned gutter of line numbers
/// that leaves continuation rows unnumbered.
pub(crate) fn guttered(
    app: &App,
    theme: &Theme,
    syntax: &Arc<SyntaxTheme>,
    content: &str,
    filetype: &str,
    digits: usize,
    width: usize,
) -> View {
    let gutter = gutter_text(content, digits, width);
    let code = opencode_ui::code::view(app, theme, syntax, Some(filetype), content)
        .wrap(WrapMode::Char)
        .grow(1.0)
        .shrink(1.0)
        .min_width(0);
    View::new(app)
        .row()
        .gap(1)
        .width(Length::Percent(100.0))
        .child(&Text::new(app, gutter).fg(theme.text.muted).shrink(0.0).width(digits as u32))
        .child(&code)
}

fn gutter_text(content: &str, digits: usize, width: usize) -> String {
    use std::fmt::Write as _;

    let blank = " ".repeat(digits);
    let mut gutter = String::new();
    for (index, line) in content.split('\n').enumerate() {
        if index != 0 {
            gutter.push('\n');
        }
        let number = index + 1;
        // Keep incremental padding for wide columns, so a large single push
        // does not change how the gutter buffer grows.
        if digits > 8 {
            let _ = write!(gutter, "{number:<digits$}");
        } else {
            append_gutter_number(&mut gutter, number, &blank);
        }
        let continuation = line.chars().count().div_ceil(width).max(1) - 1;
        for _ in 0..continuation {
            gutter.push('\n');
            gutter.push_str(&blank);
        }
    }
    gutter
}

/// Write a decimal line number, then pad from the existing blank continuation row.
fn append_gutter_number(gutter: &mut String, mut number: usize, blank: &str) {
    let mut digits = [0; usize::MAX.ilog10() as usize + 1];
    let mut start = digits.len();
    loop {
        start -= 1;
        digits[start] = b'0' + (number % 10) as u8;
        number /= 10;
        if number == 0 {
            break;
        }
    }
    let number = std::str::from_utf8(&digits[start..]).expect("decimal digits are ASCII");
    gutter.push_str(number);
    gutter.push_str(&blank[..blank.len().saturating_sub(number.len())]);
}

/// `highlightedOutput` (`formatExecuteOutput`): a JSON result, indented because code mode returns it compact,
/// optionally followed by `Warnings:` and `Logs:` sections.
fn highlighted(text: &str) -> Option<(String, Option<std::ops::Range<usize>>)> {
    if !text.starts_with('{') && !text.starts_with('[') {
        return None;
    }
    let end = json_end(text);
    let json = serde_json::from_str::<Value>(&text[..end]).ok()?;
    let tail = text[end..].trim_start();
    let rest = tail.trim_end();
    let start = text.len() - tail.len();
    Some((opencode_local::jsonc::stringify_pretty(&json), (!rest.is_empty()).then_some(start..start + rest.len())))
}

fn json_end(text: &str) -> usize {
    // Code mode normally emits compact JSON. Both trailers start with a
    // newline; neither search needs to traverse the JSON before the first LF.
    let tail = if text.len() >= 256 {
        let Some(first) = text.find('\n') else { return text.len() };
        &text[first..]
    } else {
        text
    };
    let end =
        ["\n\nWarnings:\n", "\n\nLogs:\n"].iter().filter_map(|marker| tail.find(marker)).min().unwrap_or(tail.len());
    text.len() - tail.len() + end
}

fn wrapped_rows(text: Option<&str>, width: usize, cap: usize) -> usize {
    let Some(text) = text.filter(|text| !text.is_empty()) else { return 0 };
    let width = width.max(1);
    // A row fits at most `width` four-byte scalars, plus a newline.
    // Fewer than `cap` rows cannot hold this many bytes: the last row
    // has no newline separator.
    let bytes_per_row = width.saturating_mul(4).saturating_add(1);
    if text.len() >= bytes_per_row.saturating_mul(cap.saturating_sub(1)) {
        return cap;
    }
    let mut rows = 0;
    for line in text.split('\n') {
        let next = line.chars().count().div_ceil(width).max(1);
        if next >= cap - rows {
            return cap;
        }
        rows += next;
    }
    rows
}

#[cfg(test)]
mod sizing_tests {
    use super::*;

    #[test]
    fn capped_row_bound_preserves_utf8_and_trailing_empty_lines() {
        let below = format!("{}\n{}", "🙂".repeat(5), "🙂".repeat(5));
        assert_eq!(wrapped_rows(Some(&below), 5, 3), 2);
        assert_eq!(wrapped_rows(Some(&format!("{below}\n")), 5, 3), 3);
        assert_eq!(wrapped_rows(Some(&format!("{below}x")), 5, 3), 3);
        assert_eq!(wrapped_rows(Some(&"x".repeat(65_000)), 88, 12), 12);
        assert_eq!(wrapped_rows(Some("not empty"), usize::MAX, 13), 1);
        assert_eq!(wrapped_rows(Some("hello"), 0, 0), 0);
        assert_eq!(wrapped_rows(Some(""), 0, 1), 0);
    }

    #[test]
    fn gutter_numbers_and_continuation_rows_keep_original_padding() {
        assert_eq!(gutter_text("x\nÉ🧪\n\nz", 3, 1), "1  \n2  \n   \n3  \n4  ");
        let text = "\n".repeat(101);
        for digits in [0, 1, 2, 3, 8, 9, 32] {
            let expected = (1..=102).map(|number| format!("{number:<digits$}")).collect::<Vec<_>>().join("\n");
            assert_eq!(gutter_text(&text, digits, 60), expected);
        }
        for number in [1, 9, 10, 99, 100, 999, 1000, usize::MAX] {
            let mut actual = String::new();
            append_gutter_number(&mut actual, number, "     ");
            assert_eq!(actual, format!("{number:<5}"));
        }
    }

    #[test]
    fn execute_draws_share_the_captured_code() {
        let code = Rc::new("// пример 🦀\r\n".repeat(4096));
        let snapshot = Snapshot {
            code: Some(Rc::clone(&code)),
            output: Some("unchanged result".to_owned()),
            phase: Phase::Running { failed: false },
        };
        for shown in [Shown::new(&snapshot), Shown::new(&snapshot)] {
            assert!(Rc::ptr_eq(shown.code.as_ref().unwrap(), &code));
            assert_eq!(shown.text.as_deref(), Some("unchanged result"));
            assert_eq!(shown.status, "Running");
        }
    }

    #[test]
    fn execute_refresh_keeps_only_the_exact_code_owner() {
        let state = |code: &str, output: Option<&str>, failed| {
            serde_json::from_value::<SessionMessageAssistantToolState>(if let Some(output) = output {
                json!({"status": "completed", "input": {"code": code}, "metadata": {"error": failed},
                    "content": [{"type": "text", "text": output}]})
            } else {
                json!({"status": "running", "input": {"code": code}, "metadata": {"error": failed}})
            })
            .unwrap()
        };
        let running = Phase::Running { failed: false };
        let finished = Phase::Finished { failed: false, completed: true, took_ms: Some(12.0) };
        let code = "const a = 'α'".repeat(2048);
        let mut snapshot = Snapshot::project(&state(&code, None, false), running);
        let owner = Rc::downgrade(snapshot.code.as_ref().unwrap());
        assert!(!snapshot.refresh(&state(&code, None, false), running));
        assert!(snapshot.refresh(&state(&code, Some("result"), false), finished));
        assert!(Weak::ptr_eq(&owner, &Rc::downgrade(snapshot.code.as_ref().unwrap())));
        assert_eq!(snapshot.output.as_deref(), Some("result"));
        let revised = code.replacen('α', "β", 1);
        assert_eq!(code.len(), revised.len());
        assert!(snapshot.refresh(&state(&revised, Some("result"), false), finished));
        assert!(owner.upgrade().is_none());
        assert_eq!(snapshot.code.as_deref().map(String::as_str), Some(revised.as_str()));
        assert_eq!(snapshot.output.as_deref(), Some("result"));
    }

    #[test]
    fn execute_code_pane_reuses_only_exact_source_and_geometry() {
        let app = opentui::testing::TestApp::new(100, 35);
        let theme =
            opencode_ui::theme::Catalog::default().load("opencode", opencode_ui::theme::ThemeMode::Dark).unwrap().theme;
        let syntax = opencode_ui::code::syntax_theme(&theme);
        let owner = Rc::new(String::from("let a = 1;"));
        let mut shown = Shown {
            title: "execute".to_owned(),
            label: "Code",
            filetype: Some("typescript"),
            code: Some(owner.clone()),
            text: None,
            highlighted: None,
            failed: false,
            completed: false,
            status: "Running".to_owned(),
        };
        let mut previous = None;
        let first = code_pane(&app, &theme, &syntax, &shown, 90, 1, &mut previous).element().id();
        shown.text = Some("new output".to_owned());
        let updated = code_pane(&app, &theme, &syntax, &shown, 90, 1, &mut previous).element().id();
        assert_eq!(first, updated);
        let narrow = code_pane(&app, &theme, &syntax, &shown, 80, 1, &mut previous).element().id();
        assert_ne!(updated, narrow);
        let wide_gutter = code_pane(&app, &theme, &syntax, &shown, 80, 2, &mut previous).element().id();
        assert_ne!(narrow, wide_gutter);
        shown.code = Some(Rc::new("let a = 2;".to_owned()));
        let revised = code_pane(&app, &theme, &syntax, &shown, 80, 2, &mut previous).element().id();
        assert_ne!(wide_gutter, revised);
    }

    #[test]
    fn gutter_digits_count_empty_lines_and_decimal_boundaries() {
        let mut shown = Shown {
            title: String::new(),
            label: "Code",
            filetype: None,
            code: None,
            text: None,
            highlighted: None,
            failed: false,
            completed: true,
            status: String::new(),
        };
        assert_eq!(shown.digits(), 1);
        for (lines, digits) in [(1, 1), (9, 1), (10, 2), (99, 2), (100, 3), (1000, 4), (10_000, 5)] {
            shown.code = Some(Rc::new("\r\n".repeat(lines - 1)));
            shown.highlighted = Some(("{}".into(), None));
            assert_eq!(shown.digits(), digits);
            shown.highlighted = Some(("\n".repeat(lines), None));
            let more = if matches!(lines, 9 | 99) { digits + 1 } else { digits };
            assert_eq!(shown.digits(), more);
        }
    }
}

pub struct Machine { snapshot: Snapshot, pane: Option<CodePane> }
impl Machine {
 pub fn new(part: &SessionMessageAssistantTool)->Self{ Self{ snapshot: Snapshot::capture(part), pane:None } }
 pub fn refresh(&mut self, part: &SessionMessageAssistantTool)->bool { self.snapshot.refresh(&part.state,Phase::of(part)) }
 pub fn redraw(&mut self, app:&App, theme:&Theme, syntax:&Arc<SyntaxTheme>, scroll:&ScrollBox, width:usize, cap:usize) {
 let shown=Shown::new(&self.snapshot); let digits=shown.digits();
 scroll.height(shown.height(width,digits,cap) as u32);
 scroll.content_view().clear();
 scroll.content_view().add(&content(app,theme,syntax,&shown,width,digits,&mut self.pane));
 }
}

}
use opencode_api::generated::SessionMessageAssistantTool;
use serde_json::{Value,json};
use opentui::prelude::*;
use opentui::testing::TestApp;
use opencode_ui::theme::{Theme,ThemeMode,Catalog};
use std::sync::Arc;
fn tool(code:&str, phase:&str, output:&str, failed:bool)->SessionMessageAssistantTool {
 let input=json!({"code":code});
 let state=match phase {
 "running"=>json!({"status":"running","input":input,"metadata":{"error":failed}}),
 "completed"=>json!({"status":"completed","input":input,"metadata":{"error":failed},"content":[{"type":"text","text":output}]}),
 _=>panic!()
 };
 serde_json::from_value(json!({"type":"tool","id":"c1","name":"execute","state":state,"time":{"created":1000,"ran":1001,"completed":if phase=="completed"{2000}else{0}}})).unwrap()
}
fn main(){let a: Vec<_> = std::env::args().collect();let lines=a[2].parse().unwrap();let n=a[3].parse().unwrap();let draw=a[5]=="draw";if a[1]=="old"{measure(|p|Box::new(old::Machine::new(p)),lines,n,&a[4],draw)}else{measure(|p|Box::new(new::Machine::new(p)),lines,n,&a[4],draw)}}
fn make_app()->(TestApp,Theme,Arc<opentui::syntax::SyntaxTheme>,ScrollBox){
 let app=TestApp::new(100,35);
 let theme=Catalog::default().load("opencode",ThemeMode::Dark).unwrap().theme;
 let syntax=opencode_ui::code::syntax_theme(&theme);
 let scroll=ScrollBox::new(&app).scrollbars(false).width(Length::Percent(100.0));
 app.root().add(&scroll);
 (app,theme,syntax,scroll)
}
fn code(lines:usize)->String {
 (0..lines).map(|i|format!("const x{i} = \"αβ wide line {} 🧪\"; // test\n", "x".repeat(i%23))).collect()
}
trait Machine {
 fn refresh(&mut self,part:&SessionMessageAssistantTool)->bool;
 fn redraw(&mut self,app:&App,theme:&Theme,syntax:&Arc<opentui::syntax::SyntaxTheme>,scroll:&ScrollBox,width:usize,cap:usize);
}
macro_rules! implement {
 ($ty:path) => { impl Machine for $ty {
 fn refresh(&mut self,part:&SessionMessageAssistantTool)->bool{ self.refresh(part) }
 fn redraw(&mut self,app:&App,theme:&Theme,syntax:&Arc<opentui::syntax::SyntaxTheme>,scroll:&ScrollBox,width:usize,cap:usize) {self.redraw(app,theme,syntax,scroll,width,cap)}
 }};
}
implement!(old::Machine); implement!(new::Machine);
fn trace(maker: impl FnOnce(&SessionMessageAssistantTool)->Box<dyn Machine>)->Vec<(opentui::native::Capture,(f64,f64),Option<String>,bool)> {
 let (app,theme,syntax,scroll)=make_app();
 let a=code(90); let b=a.replace("x45 =","y45 =");
 let states=[
 (tool("", "running","",false),96),
 (tool(&a,"running","",false),96),
 (tool(&a,"running","",true),96),
 (tool(&a,"completed","{\"a\":1}\n\nLogs:\nhello",false),96),
 (tool(&a,"completed","{\"a\":1}\n\nLogs:\nhello",false),84),
 (tool(&a,"completed",&json!({"many":vec![1;120]}).to_string(),false),84),
 (tool(&b,"completed","plain output 🚀",false),84),
 (tool(&b,"completed","plain output 🚀",false),84),
 (tool("", "running","",false),96),
 ];
 let mut machine=maker(&states[0].0);
 let mut trace=Vec::new();
 let mut prior_width=0;
 for (i,(part,width)) in states.iter().enumerate(){
  let changed=machine.refresh(part);
  if i==0 || changed || *width!=prior_width{
   machine.redraw(&app,&theme,&syntax,&scroll,*width,29);
  }
  prior_width=*width;
  let cap=app.render();
  if i==1 {
   app.drag((7,2),(18,2));
   assert!(app.selected_text().is_some(),"selection did not touch actual code pane");
  }
  if i==3 {scroll.scroll_to_bottom(); app.render();}
  trace.push((cap,scroll.scroll_position(),app.selected_text(),changed));
 }
 trace
}
#[test]fn retained_code_pane_screen_focus_selection_scroll_parity(){
 let old=trace(|part|Box::new(old::Machine::new(part)));
 let new=trace(|part|Box::new(new::Machine::new(part)));
 for (i,(a,b)) in old.iter().zip(&new).enumerate() {assert_eq!(a,b,"{i}");}
 assert!(old[2].2.is_none());
}
fn memory()->String{
 let a=std::fs::read_to_string("/proc/self/smaps_rollup").unwrap();
 let b=std::fs::read_to_string("/proc/self/status").unwrap();
 format!("{} {}",a.lines().find(|x|x.starts_with("Pss_Anon:")).unwrap(),b.lines().find(|x|x.starts_with("VmHWM:")).unwrap())
}
fn measure(maker:impl FnOnce(&SessionMessageAssistantTool)->Box<dyn Machine>,lines:usize,loops:usize,mode:&str,draw:bool){
 let (app,theme,syntax,scroll)=make_app(); app.set_verify(false);
 let a=code(lines); let b=a.replace("x0 =", "y0 =");
 let states = match mode {
 "phase"=>vec![tool(&a,"running","",false),tool(&a,"completed","{\"a\":1}\n\nLogs:\nhello",false)],
 "changed"=>vec![tool(&a,"running","",false),tool(&b,"completed","result",false)],
 "steady"=>vec![tool(&a,"running","",false)],
 _=>panic!(),
 };
 let mut machine=maker(&states[0]);
 machine.redraw(&app,&theme,&syntax,&scroll,96,29); app.present().unwrap();
 let start=std::time::Instant::now(); let mut changes=0;
 for i in 0..loops {
 let part=&states[(i+1)%states.len()];
 if machine.refresh(part) { changes+=1; machine.redraw(&app,&theme,&syntax,&scroll,96,29); }
 if draw{app.present().unwrap();}
 }
 let ns=start.elapsed().as_nanos();
 println!("{ns} {changes} {} {}",a.len(),memory());
}
