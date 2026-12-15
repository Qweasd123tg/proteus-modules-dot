// Compile against unchanged or modified SDK. No backend, files, or provider.
use proteus_extension::{Extension, Host, Result, Surface, bail, json, run, ui};

#[derive(Default)]
struct Fixture;

fn output(host: &Host, view: &str, kind: char) {
    let frame = match kind {
        's' => json!({"type":"view", "view":view, "root":ui::text("generated 🧪"),
                      "content_render":{"request_id":"fixture-placeholder"}}),
        'e' => json!({"type":"content_error", "view":view, "error":"fixture error"}),
        _ => return,
    };
    host.send(frame);
}

impl Extension for Fixture {
    fn render(&mut self, host: &mut Host, view: &str, _: Surface, _: Option<&str>) -> Result {
        let mode = host
            .content(view)
            .map(|c| c.source.clone())
            .unwrap_or_default();
        match mode.as_str() {
            "none" => return Ok(()),
            "one" => host.show(view, ui::text("first 🧪")),
            "many" => {
                host.show(view, ui::text("first 🧪"));
                host.show(view, ui::text("second 🧪"));
            }
            "error" => {
                host.show(view, ui::text("first 🧪"));
                bail!("synthetic error");
            }
            "panic" => {
                host.show(view, ui::text("first 🧪"));
                panic!("synthetic panic");
            }
            "raw" => host.send(json!({"type":"view", "view":view, "root":ui::text("raw 🧪")})),
            "raw-error" => output(host, view, 'e'),
            "foreign" => output(host, "content:other", 'e'),
            "mixed-handler" => {
                output(host, view, 'e');
                host.show(view, ui::text("typed after raw error"));
                bail!("synthetic error with raw output");
            }
            #[cfg(ack_assert_sync)]
            "concurrent" => {
                let host: &Host = host;
                std::thread::scope(|scope| {
                    // All 8 callbacks publish synchronously via the same immutable
                    // Host. Output order is not prescribed, final outcome is.
                    for kind in "sseeeses".chars() {
                        scope.spawn(move || output(host, view, kind));
                    }
                });
            }
            sequence => {
                for kind in sequence.chars() {
                    if kind == 't' {
                        host.show(view, ui::text("typed"));
                    } else {
                        output(host, view, kind);
                    }
                }
            }
        }
        Ok(())
    }
}

fn main() {
    #[cfg(ack_assert_sync)]
    {
        fn host_traits<T: Send + Sync>() {}
        host_traits::<Host>();
    }
    run(Fixture);
}
