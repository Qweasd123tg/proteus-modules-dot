//! Isolated queue/JSON-sizing characterization. No Core runtime or provider.
mod bounded_queue;
mod json_size;

use serde::Serialize;
use std::{hint::black_box, num::NonZeroU32, time::Instant};
use tokio::{runtime::Builder, sync::mpsc};

#[derive(Serialize)]
#[serde(tag = "kind", rename_all = "snake_case")]
enum Event {
    Completed { sequence: u64, role: &'static str, text: String },
}

fn event(n: usize, escaped: bool) -> Event {
    let text = if escaped {
        let base = "line one\n\"текст\"\t🦀\\";
        let mut s = base.repeat(n / base.len()); 
        while s.len() < n { s.push('a'); }
        s
    } else { "a".repeat(n) };
    Event::Completed { sequence: 7, role: "assistant", text }
}

async fn sample(mode: u8, data: Event, n: usize) -> (u128, Event) {
    // Both channels are constructed outside the timed window. Recycle one owned
    // event through the queue: no deep clone, payload construction or I/O in A/B.
    let (old_tx, mut old_rx) = mpsc::channel(64);
    let (mut new_tx, mut new_rx) = bounded_queue::channel(64, NonZeroU32::new(4*1024*1024).unwrap());
    let mut item = data;
    for warmup in [true, false] {
        let start = Instant::now();
        for _ in 0..if warmup { 2 } else { n } {
            if mode == 2 {
                new_tx.send(black_box(item)).await.unwrap(); 
                item = new_rx.recv().await.unwrap();
            } else {
                if mode == 1 { black_box(json_size::exact_encoded_len(black_box(&item)).unwrap()); }
                old_tx.send(black_box(item)).await.ok().unwrap();
                item = old_rx.recv().await.unwrap();
            }
        }
        if !warmup { return (start.elapsed().as_nanos(), item); }
    }
    unreachable!()
}
fn main() {
    let rt = Builder::new_current_thread().build().unwrap();
    rt.block_on(async {
        // All six permutations: each path is first/second/third twice.
        let order = [[0,1,2], [1,2,0], [2,0,1], [2,1,0], [0,2,1], [1,0,2]];
        for (name, bytes, escape, repetitions) in [
            ("short",64,false,8192), ("4k",4096,false,256),
            ("64k",65536,false,32), ("256k-escaped",262144,true,8),
            ("1m",1048576,false,4), ("oversize",4*1048576+1,false,2),
        ] {
            let mut item = event(bytes,escape);
            let len = json_size::exact_encoded_len(&item).unwrap();
            assert_eq!(serde_json::to_vec(&item).unwrap().len(),len); // outside timing
            let expected_len=match &item {Event::Completed {text,..}=>text.len()};
            assert_eq!(expected_len,bytes);
            for (round, permutation) in order.iter().enumerate() {
                for &mode in permutation {
                    let (ns,x) = sample(mode,item,repetitions).await;
                    // Sequence, role, text length + hash outside timed interval, 
                    // preserving the observable returned value in each mode.
                    match &x { Event::Completed {sequence,role,text} => {
                        assert_eq!((*sequence,*role,text.len()),(7,"assistant",expected_len));
                        assert_eq!(text, match &event(bytes,escape) { Event::Completed{text,..}=>text });
                    }};
                    println!("{name},{bytes},{len},{repetitions},{round},{mode},{ns}");
                    item=x;
                }
            }
        }
    });
}
