// Standalone public-API A/B. The worker is /usr/bin/printf, not a model or agent.
use anyhow::Result;
use proteus_process_host::{Framing, NewlineJsonFraming as JsonLines, ProcessSpec, ProcessTransport as Host, ReceiveFrameError};
use serde_json::{Value, json};
use std::{io::{BufRead, Write}, sync::{Arc, Mutex, mpsc}, time::{Duration, Instant}, thread};

const SEC: Duration = Duration::from_secs(2);
const LINE: &str = "{\"result\":\"ordinary last frame\"}";
fn recv<F: Framing>(host: &mut Host<F>, deadline: Duration) -> Result<(Value, bool), ReceiveFrameError> {
    #[cfg(candidate)] { host.recv_initialization_frame(deadline) }
    #[cfg(not(candidate))] { host.recv_frame(deadline).map(|frame| (frame, false)) }
}

#[derive(Clone)]
struct Gated {
    entered: mpsc::Sender<()>,
    release: Arc<Mutex<mpsc::Receiver<()>>>,
}
impl Framing for Gated {
    fn write_frame<W:Write>(&self, w: &mut W, frame: &Value) -> Result<()> { JsonLines::default().write_frame(w, frame) }
    fn read_frame<R:BufRead>(&self, r: &mut R) -> Result<Value> {
        let value = JsonLines::default().read_frame(r)?;
        self.entered.send(())?;
        self.release.lock().unwrap().recv_timeout(SEC)?;
        Ok(value)
    }
}
fn staged() -> (Host<Gated>, mpsc::Sender<()>) {
    let (en, ready) = mpsc::channel();
    let (go, unlock) = mpsc::channel();
    let spec = ProcessSpec::new("/usr/bin/printf").args(["%s\n", LINE]);
    let host = Host::spawn(&spec, Gated {entered: en, release: Arc::new(Mutex::new(unlock))}).unwrap();
    ready.recv_timeout(SEC).expect("reader decoded the complete final reply");
    assert_eq!(host.lifecycle().wait_for_exit(SEC).unwrap().unwrap().code(), Some(0));
    (host, go)
}
#[test]
fn completed_child_final_frame_is_the_first_result() {
    let (mut h, go) = staged();
    let t = thread::spawn(move || {thread::sleep(Duration::from_millis(8)); go.send(()).unwrap();});
    let got = recv(&mut h, Duration::from_millis(500));
    t.join().unwrap();
    println!("first receive: {got:?}");
    assert_eq!(got.unwrap(),(json!({"result":"ordinary last frame"}), true));
    assert!(matches!(recv(&mut h, SEC), Err(ReceiveFrameError::ReaderStopped { .. })));
}
#[test]
fn no_output_ordinary_exit_is_not_a_reply() {
    let mut h = Host::spawn(&ProcessSpec::new("/usr/bin/true"), JsonLines::default()).unwrap();
    assert_eq!(h.lifecycle().wait_for_exit(SEC).unwrap().unwrap().code(), Some(0));
    let start = Instant::now();
    let got = recv(&mut h, Duration::from_millis(500));
    println!("empty stdout: {got:?}, elapsed={:?}", start.elapsed());
    assert!(matches!(got, Err(ReceiveFrameError::ReaderStopped { .. })));
}
#[test]
fn no_output_failed_child_is_not_a_reply() {
    let mut h = Host::spawn(&ProcessSpec::new("/usr/bin/false"), JsonLines::default()).unwrap();
    assert_eq!(h.lifecycle().wait_for_exit(SEC).unwrap().unwrap().code(), Some(1));
    let got = recv(&mut h, Duration::from_millis(500));
    println!("failed child: {got:?}");
    assert!(matches!(got, Err(ReceiveFrameError::ReaderStopped { .. })));
}
#[test]
fn caller_deadline_still_bounds_delayed_publication() {
    let (mut h, go) = staged();
    let start = Instant::now();
    let got = recv(&mut h, Duration::from_millis(5));
    let elapsed = start.elapsed();
    go.send(()).unwrap();
    println!("held reader: {got:?}, elapsed={elapsed:?}");
    assert!(got.is_err());
    assert!(elapsed < Duration::from_millis(90), "short deadline expanded: {elapsed:?}");
}
#[test]
fn live_child_reply_and_regular_reader_unchanged() {
    let mut h = Host::spawn(&ProcessSpec::new("/usr/bin/cat"), JsonLines::default()).unwrap();
    assert!(h.lifecycle().try_exit().unwrap().is_none());
    h.send_frame(json!({"state":"one"})).unwrap();
    assert_eq!(recv(&mut h, SEC).unwrap(),(json!({"state":"one"}), false));
    h.send_frame(json!({"state":"two"})).unwrap();
    assert_eq!(h.recv_frame(SEC).unwrap(),json!({"state":"two"}));
    assert!(h.try_recv_frame().unwrap().is_none());
}
