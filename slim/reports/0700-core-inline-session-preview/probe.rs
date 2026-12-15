use proteus_session_semantics::{
    model_standard::{CanonicalMessage, MessageRole},
    session_preview::{canonical, from_text_row_iter, from_text_rows},
};
use std::{
    cell::{Cell, RefCell},
    io::{self, Write},
    panic::{self, AssertUnwindSafe},
};

struct Trace {
    events: RefCell<Vec<String>>,
    stop: usize,
}
impl Trace {
    fn push(&self, value: String) {
        let mut events = self.events.borrow_mut();
        events.push(value);
        let index = events.len();
        drop(events);
        if index == self.stop {
            panic!("planned single interruption");
        }
    }
}

struct Guard<'a>(&'a Trace, &'static str);
impl Guard<'_> {
    fn hit(&self, index: usize) {
        self.0.push(format!("{}:{index}", self.1))
    }
}
impl Drop for Guard<'_> {
    fn drop(&mut self) {
        self.0.push(format!("drop:{}", self.1));
    }
}

struct Row<'a> {
    index: usize,
    user: bool,
    body: &'a str,
}
struct Rows<'a> {
    events: &'a Trace,
    rows: &'a [Row<'a>],
    cursor: usize,
    cloned: bool,
}
impl<'a> Clone for Rows<'a> {
    fn clone(&self) -> Self {
        self.events.push("clone".into());
        Self {
            cloned: true,
            ..*self
        }
    }
}
impl<'a> Iterator for Rows<'a> {
    type Item = &'a Row<'a>;
    fn next(&mut self) -> Option<Self::Item> {
        self.events
            .push(format!("next:{}:{}", self.cloned as u8, self.cursor));
        let next = self.rows.get(self.cursor);
        self.cursor += 1;
        next
    }
}
impl Drop for Rows<'_> {
    fn drop(&mut self) {
        self.events.push(format!("drop:rows:{}", self.cloned as u8));
    }
}

fn excerpt(s: &str) -> Option<String> {
    let s = s.trim();
    if s.is_empty() {
        return None;
    }
    let mut prefix: String = s.chars().take(160).collect();
    if prefix.len() < s.len() {
        prefix.push_str("...");
    }
    Some(prefix)
}

fn attempt(
    rows: &[Row<'_>],
    slice: bool,
    dynamic: bool,
    stop: usize,
    out: &mut impl Write,
) -> usize {
    let trace = Trace {
        events: RefCell::new(vec![]),
        stop,
    };
    let result = panic::catch_unwind(AssertUnwindSafe(|| {
        let flag = Guard(&trace, "predicate");
        let extract = Guard(&trace, "extract");
        let seen = Cell::new(0u16);
        let predicate = move |r: &Row<'_>| {
            flag.hit(r.index);
            r.user
        };
        // Bind closures through the actual HRTB on each entry point.
        macro_rules! extractor {
            () => {
                move |r| {
                    extract.hit(r.index);
                    let bit = 1 << r.index;
                    let first = seen.replace(seen.get() | bit) & bit == 0;
                    if dynamic && first && r.user {
                        " "
                    } else {
                        r.body
                    }
                }
            };
        }
        if slice {
            from_text_rows(rows, predicate, extractor!())
        } else {
            from_text_row_iter(
                Rows {
                    events: &trace,
                    rows,
                    cursor: 0,
                    cloned: false,
                },
                predicate,
                extractor!(),
            )
        }
    }));
    let events = trace.events.into_inner();
    if stop == 0 {
        let expected = if dynamic {
            None
        } else {
            rows.iter().filter(|r| r.user).find_map(|r| excerpt(r.body))
        }
        .or_else(|| rows.iter().find_map(|r| excerpt(r.body)));
        assert_eq!(result.as_ref().unwrap(), &expected);
    } else {
        assert!(result.is_err());
    }
    writeln!(
        out,
        "{slice} {dynamic} {stop} {:?} {}",
        result.ok(),
        events.join(",")
    )
    .unwrap();
    events.len()
}

fn main() {
    let hook = panic::take_hook();
    panic::set_hook(Box::new(|_| {}));
    let mut out = io::BufWriter::new(io::stdout().lock());
    let threshold = "e\u{301}界🦀".repeat(40);
    let longer = format!("{}字 ", threshold);
    let spaces = format!("{}\t\u{a0}", threshold);
    let suffix = format!("{} \t🦀", "Я".repeat(159));
    let choices = [
        (false, ""),
        (true, " \u{2003}"),
        (false, " fallback\n"),
        (true, " lead "),
        (true, &longer),
        (false, &spaces),
        (true, &suffix),
    ];
    let mut ordinary = 0;
    let mut interrupted = 0;
    let mut count = 0;
    for len in 0..=4 {
        for raw in 0..choices.len().pow(len) {
            let mut id = raw;
            let rows: Vec<_> = (0..len as usize)
                .map(|index| {
                    let (user, body) = choices[id % choices.len()];
                    id /= choices.len();
                    Row { index, user, body }
                })
                .collect();
            let canonical_rows: Vec<_> = rows
                .iter()
                .map(|r| {
                    CanonicalMessage::text(
                        if r.user {
                            MessageRole::User
                        } else {
                            MessageRole::Assistant
                        },
                        r.body,
                    )
                })
                .collect();
            let actual = canonical(&canonical_rows);
            let expected = rows
                .iter()
                .filter(|r| r.user)
                .find_map(|r| excerpt(r.body))
                .or_else(|| rows.iter().find_map(|r| excerpt(r.body)));
            assert_eq!(actual, expected);
            writeln!(out, "{len} {raw} {actual:?}").unwrap();
            count += 1;
            for slice in [false, true] {
                for dynamic in [false, true] {
                    let max = attempt(&rows, slice, dynamic, 0, &mut out);
                    ordinary += 1;
                    if len <= 2 || raw % 97 == 0 {
                        for index in 1..=max {
                            attempt(&rows, slice, dynamic, index, &mut out);
                            interrupted += 1;
                        }
                    }
                }
            }
        }
    }
    out.flush().unwrap();
    panic::set_hook(hook);
    eprintln!("canonical={count}, ordinary={ordinary}, interrupted={interrupted}");
}
