use std::{
    alloc::{GlobalAlloc, Layout, System},
    process::ExitStatus,
    os::unix::process::ExitStatusExt,
    sync::atomic::{AtomicBool, AtomicUsize, Ordering::Relaxed},
};
const HEAD_LIMIT_BYTES: usize = 32 * 1024;
const TAIL_LIMIT_BYTES: usize = 32 * 1024;
struct Meter;
static LIVE: AtomicUsize = AtomicUsize::new(0);
static PEAK: AtomicUsize = AtomicUsize::new(0);
static REQUESTS: AtomicUsize = AtomicUsize::new(0);
static BYTES: AtomicUsize = AtomicUsize::new(0);
static TRACK: AtomicBool = AtomicBool::new(false);
#[global_allocator]
static ALLOC: Meter = Meter;
unsafe impl GlobalAlloc for Meter {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        let out = unsafe { System.alloc(layout) };
        if !out.is_null() {
            let size = layout.size();
            let now = LIVE.fetch_add(size, Relaxed) + size;
            if TRACK.load(Relaxed) {
                PEAK.fetch_max(now, Relaxed);
                REQUESTS.fetch_add(1, Relaxed);
                BYTES.fetch_add(size, Relaxed);
            }
        }
        out
    }
    unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
        LIVE.fetch_sub(layout.size(), Relaxed);
        unsafe { System.dealloc(ptr, layout) };
    }
}
fn measure<T>(operation: impl FnOnce() -> T) -> (T, (usize, usize, usize)) {
    let start = LIVE.load(Relaxed);
    PEAK.store(start, Relaxed);
    REQUESTS.store(0, Relaxed);
    BYTES.store(0, Relaxed);
    TRACK.store(true, Relaxed);
    let result = operation();
    TRACK.store(false, Relaxed);
    (result,(PEAK.load(Relaxed) - start, REQUESTS.load(Relaxed), BYTES.load(Relaxed)))
}
fn main() {
    let short = "normal: Привет\n".repeat(409);
    let cap = "x".repeat(65534) + "é";
    let wrap = "x".repeat(32767) + "é" + &"q".repeat(32801) + "Привет";
    let broken = [0xF0, b'(', 0x8C, b'(', 0xE2, 0x82];
    for (case, stdout, stderr) in [
        ("short", short.as_bytes(), &b""[..]),
        ("limit", cap.as_bytes(), &b""[..]),
        ("both", cap.as_bytes(), short.as_bytes()),
        ("stderr", &b""[..], cap.as_bytes()),
        ("truncated", wrap.as_bytes(), &b""[..]),
        ("invalid", broken.as_slice(), &b""[..]),
    ] {
        let prior = before::capture(stdout, stderr);
        let candidate = after::capture(stdout, stderr);
        let (a, m) = measure(|| before::render_output("call".into(), prior, false, 30_000, serde_json::json!({"cwd":"synthetic"})));
        let (b, n) = measure(|| after::render_output("call".into(), candidate, false, 30_000, serde_json::json!({"cwd":"synthetic"})));
        assert_eq!(a, b, "{case}");
        println!("{case}: output={} before={m:?} after={n:?}", a.len());
    }
}

mod before {
use super::*;
pub(super) struct BoundedBuffer {
    pub(super) head: Vec<u8>,
    pub(super) tail: std::collections::VecDeque<u8>,
    pub(super) original_len: usize,
}

impl BoundedBuffer {
    pub(super) fn new() -> Self {
        Self {
            head: Vec::new(),
            tail: std::collections::VecDeque::new(),
            original_len: 0,
        }
    }

    pub(super) fn push(&mut self, data: &[u8]) {
        self.original_len += data.len();
        let mut rest = data;
        if self.head.len() < HEAD_LIMIT_BYTES {
            let take = (HEAD_LIMIT_BYTES - self.head.len()).min(rest.len());
            self.head.extend_from_slice(&rest[..take]);
            rest = &rest[take..];
        }
        if rest.is_empty() {
            return;
        }
        self.tail.extend(rest.iter().copied());
        if self.tail.len() > TAIL_LIMIT_BYTES {
            let excess = self.tail.len() - TAIL_LIMIT_BYTES;
            self.tail.drain(..excess);
        }
    }

    pub(super) fn truncated(&self) -> bool {
        self.original_len > self.head.len() + self.tail.len()
    }

    pub(super) fn to_text(&self) -> String {
        let tail_bytes: Vec<u8> = self.tail.iter().copied().collect();
        if !self.truncated() {
            let mut bytes = self.head.clone();
            bytes.extend_from_slice(&tail_bytes);
            return String::from_utf8_lossy(&bytes).into_owned();
        }
        // A byte limit may split a valid scalar. Trim only the incomplete
        // boundary fragments, keeping genuine malformed bytes lossy-visible.
        let head_end = match std::str::from_utf8(&self.head) {
            Err(error) if error.error_len().is_none() => error.valid_up_to(),
            _ => self.head.len(),
        };
        let tail_start = tail_bytes
            .iter()
            .take(3)
            .take_while(|byte| **byte & 0xc0 == 0x80)
            .count();
        let head = String::from_utf8_lossy(&self.head[..head_end]);
        let tail = String::from_utf8_lossy(&tail_bytes[tail_start..]);
        let omitted = self.original_len - head_end - (tail_bytes.len() - tail_start);
        format!(
            "{head}\n{}\n{tail}",
            omitted_marker(omitted, self.original_len)
        )
    }
}

/// Единый формат маркера усечения для терминальных tools (`shell`,
/// `exec_command`/`write_stdin`).
pub(super) fn omitted_marker(omitted: usize, total: usize) -> String {
    format!("[... omitted {omitted} of {total} bytes ...]")
}

pub(super) struct ShellOutput {
    pub(super) status: ExitStatus,
    pub(super) stdout: BoundedBuffer,
    pub(super) stderr: BoundedBuffer,
}

use serde_json::{Value, json};

pub(super) fn render_output(
    call_id: String,
    output: ShellOutput,
    timed_out: bool,
    timeout_ms: u64,
    mut metadata: Value,
) -> String {
    let stdout = output.stdout.to_text();
    let stderr = output.stderr.to_text();
    let status = output.status.code();
    let success = output.status.success() && !timed_out;
    let mut rendered = stdout;
    if !stderr.is_empty() {
        if !rendered.is_empty() {
            rendered.push('\n');
        }
        rendered.push_str(&stderr);
    }
    let error_msg = if timed_out {
        Some(format!("process timed out after {timeout_ms}ms"))
    } else if !success {
        Some(match status {
            Some(code) => format!("process exited with code {code}"),
            None => "process terminated by signal".to_owned(),
        })
    } else {
        None
    };
    metadata["exit_code"] = json!(status);
    metadata["stdout_bytes"] = json!(output.stdout.original_len);
    metadata["stderr_bytes"] = json!(output.stderr.original_len);
    metadata["stdout_truncated"] = json!(output.stdout.truncated());
    metadata["stderr_truncated"] = json!(output.stderr.truncated());
    metadata["timed_out"] = json!(timed_out);
    metadata["timeout_ms"] = json!(timeout_ms);
    json!({
        "call_id": call_id, "ok": success, "output": rendered,
        "content": [], "error": error_msg, "metadata": metadata,
    })
    .to_string()
}

pub(super) fn capture(stdout: &[u8], stderr: &[u8]) -> ShellOutput {
    let mut out = ShellOutput {
        status: ExitStatus::from_raw(0),
        stdout: BoundedBuffer::new(),
        stderr: BoundedBuffer::new(),
    };
    for chunk in stdout.chunks(8192) { out.stdout.push(chunk); }
    for chunk in stderr.chunks(8192) { out.stderr.push(chunk); }
    out
}
}

mod after {
use super::*;
pub(super) struct BoundedBuffer {
    pub(super) head: Vec<u8>,
    pub(super) tail: std::collections::VecDeque<u8>,
    pub(super) original_len: usize,
}

impl BoundedBuffer {
    pub(super) fn new() -> Self {
        Self {
            head: Vec::new(),
            tail: std::collections::VecDeque::new(),
            original_len: 0,
        }
    }

    pub(super) fn push(&mut self, data: &[u8]) {
        self.original_len += data.len();
        let mut rest = data;
        if self.head.len() < HEAD_LIMIT_BYTES {
            let take = (HEAD_LIMIT_BYTES - self.head.len()).min(rest.len());
            self.head.extend_from_slice(&rest[..take]);
            rest = &rest[take..];
        }
        if rest.is_empty() {
            return;
        }
        self.tail.extend(rest.iter().copied());
        if self.tail.len() > TAIL_LIMIT_BYTES {
            let excess = self.tail.len() - TAIL_LIMIT_BYTES;
            self.tail.drain(..excess);
        }
    }

    pub(super) fn truncated(&self) -> bool {
        self.original_len > self.head.len() + self.tail.len()
    }

    pub(super) fn into_text(self) -> String {
        let truncated = self.truncated();
        let Self {
            mut head,
            tail,
            original_len,
        } = self;
        if !truncated {
            // Decode the whole stream at once, including a scalar straddling
            // the split. Valid UTF-8 can take ownership of the byte buffer.
            let (first, second) = tail.as_slices();
            head.reserve(tail.len());
            head.extend_from_slice(first);
            head.extend_from_slice(second);
            drop(tail);
            return String::from_utf8(head)
                .unwrap_or_else(|error| String::from_utf8_lossy(error.as_bytes()).into_owned());
        }
        // A byte limit may split a valid scalar. Trim only the incomplete
        // boundary fragments, keeping genuine malformed bytes lossy-visible.
        let tail_bytes = Vec::from(tail);
        let head_end = match std::str::from_utf8(&head) {
            Err(error) if error.error_len().is_none() => error.valid_up_to(),
            _ => head.len(),
        };
        let tail_start = tail_bytes
            .iter()
            .take(3)
            .take_while(|byte| **byte & 0xc0 == 0x80)
            .count();
        let head = String::from_utf8_lossy(&head[..head_end]);
        let tail = String::from_utf8_lossy(&tail_bytes[tail_start..]);
        let omitted = original_len - head_end - (tail_bytes.len() - tail_start);
        format!(
            "{head}\n{}\n{tail}",
            omitted_marker(omitted, original_len)
        )
    }
}

/// Единый формат маркера усечения для терминальных tools (`shell`,
/// `exec_command`/`write_stdin`).
pub(super) fn omitted_marker(omitted: usize, total: usize) -> String {
    format!("[... omitted {omitted} of {total} bytes ...]")
}

pub(super) struct ShellOutput {
    pub(super) status: ExitStatus,
    pub(super) stdout: BoundedBuffer,
    pub(super) stderr: BoundedBuffer,
}

use serde_json::{Value, json};

pub(super) fn render_output(
    call_id: String,
    output: ShellOutput,
    timed_out: bool,
    timeout_ms: u64,
    mut metadata: Value,
) -> String {
    let ShellOutput {
        status,
        stdout,
        stderr,
    } = output;
    let success = status.success() && !timed_out;
    let status = status.code();
    metadata["exit_code"] = json!(status);
    metadata["stdout_bytes"] = json!(stdout.original_len);
    metadata["stderr_bytes"] = json!(stderr.original_len);
    metadata["stdout_truncated"] = json!(stdout.truncated());
    metadata["stderr_truncated"] = json!(stderr.truncated());
    let mut rendered = stdout.into_text();
    let stderr = stderr.into_text();
    if rendered.is_empty() {
        rendered = stderr;
    } else if !stderr.is_empty() {
        rendered.push('\n');
        rendered.push_str(&stderr);
    }
    let error_msg = if timed_out {
        Some(format!("process timed out after {timeout_ms}ms"))
    } else if !success {
        Some(match status {
            Some(code) => format!("process exited with code {code}"),
            None => "process terminated by signal".to_owned(),
        })
    } else {
        None
    };
    metadata["timed_out"] = json!(timed_out);
    metadata["timeout_ms"] = json!(timeout_ms);
    json!({
        "call_id": call_id, "ok": success, "output": rendered,
        "content": [], "error": error_msg, "metadata": metadata,
    })
    .to_string()
}

pub(super) fn capture(stdout: &[u8], stderr: &[u8]) -> ShellOutput {
    let mut out = ShellOutput {
        status: ExitStatus::from_raw(0),
        stdout: BoundedBuffer::new(),
        stderr: BoundedBuffer::new(),
    };
    for chunk in stdout.chunks(8192) { out.stdout.push(chunk); }
    for chunk in stderr.chunks(8192) { out.stderr.push(chunk); }
    out
}
}
