# TUI actual integration diagnostic — no numbered patch

Status: **12/12 PASS** (nine normal fresh scenarios and three separate allocation-site runs). No product edit, pin, contract, branch publication or claimed acceleration. Synthetic headless native OpenTUI, diagnostic unoptimized test profile, no user data/live server/GPU/Desktop. The fixture is not a real 50k-message session. This is a measurement baseline for architecture selection, not a patch.

## Exact provenance

- Current cumulative source `<workspace>/restored/tui-current-ce0f`, HEAD `ce0fb189766649bf7780018b6e11c98e517b1fb9`, cumulative through #1406; `git diff --binary` SHA256 `e521f8c4b5615bfe526be4cadce222e4122b0fda0e52bb22b6d34dd0a83460b8`; lock SHA `09771dfa222e7ebdd07d001c254871ce5e83a7992c5b4be0cc0e7ee5bd36f5c1`, unchanged before and after build. AGENTS.md read. Source tree not altered by this diagnostic.
- `cargo test -p opencode-tui --test all --no-run --locked --offline`, Rust/Cargo 1.100.1, one Cargo job, CPU7, pinned `tui-native-env.sh`, incremental=0/test debug=0, `CPATH` unset unlike some preceding manual gates (this triggered rebuild; coordinator elected to continue after ring). Actual fresh artifact `<workspace>/restored/tui-target/debug/build/opencode-tui/18bb3e768445bcff/out/all-18bb3e768445bcff`, SHA256 `77051005f61ae3054f33e537b7dd15984f62d1d56ffbdcb244196e34d2b49f36`, fresh mtime / changed hash vs old artifact, no missing ldd library. Build exit0, elapsed 970.32s. Build wrapper max RSS (1,795,048 KiB) is compiler resource, not product memory.
- Fresh separate process per run, CPU8, private HOME/XDG/TMP, `--ignored --exact perf::<scenario> --nocapture --test-threads=1`, same artifact. No concurrent compilers or profiles. Fake Memory transport roots=None. All raw logs exit0 and `1 passed`. Raw normal JSON first parser incorrectly missed `PERF` prefixed by libtest output; corrected offline normalization only, no rerun or edited raw logs.
- Source `packages/cli-rs/crates/tui/tests/all/perf.rs`, `tests/all/support/{probe,heap}.rs`. Long fixture TURNS250/PARTS20 (500 messages/5000 parts), stream SHORT fixture 20 turns. The stream has 20,000 text deltas, 2,000 tool deltas, 500 progress and seven other events, batches of20. `tool_stream` drives a stable sibling shell output with 2 MiB data, 200 updates. Frame count not recorded; commands/event counts and conditional rendering cannot be treated as FPS.

## Nine normal runs — no allocation-site sampling

CPU and wall milliseconds from phase Probe. Heap columns are bytes: cumulative Rust allocation churn, measured-thread phase peak/kept above initial measurement state and all-thread peak. HWM is separately sampled Linux process total KiB (includes harness/native/logging/allocator, not PSS; not guaranteed complete process peak). Native allocator sample columns only measured by probe for scroll_all/tool_stream. Dash means not recorded. No PMU instruction count (`null` all). Each is one fresh baseline, not a speed A/B.

|Scenario|Units|CPU ms|Wall ms|Thread allocs|Thread bytes|Thread peak|Thread kept|All peak|Native malloc peak|Native malloc kept|Max loaded|Observed HWM KiB|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|scroll_all|1971|38970.359|40756.673|11206578|1025421710|5269629|2542514|10422789|18221856|12994880|380|101064|
|open_long|1|168.744|170.917|11286|1773701|990319|924727|1369477|-|-|-|82408|
|page_back|1|110.025|111.211|16676|2620948|1321389|1048929|2121644|-|-|-|82156|
|jump_home_end|14|513.018|552.714|76090|13044435|1748762|1347690|2136906|-|-|-|83720|
|scroll|403|2569.442|2694.283|203842|54542799|3356469|872937|4861096|-|-|-|95340|
|stream|22507|51593.603|52150.223|137300|118244434|8403139|8305828|8663783|-|-|-|144640|
|tool_stream|200|2004.577|2044.372|61895|17461090|93801|27723|95769|173760|147344|-|85968|
|store_stream|22507|403.270|420.866|55|591221|298378|256815|622929|-|-|-|47048|
|decode_events|20000|648.649|680.164|134009|6021269|19909|0|19909|-|-|-|35932|

Interpretation:
- `scroll_all` 1971 steps includes per-step `app.text()` capture of all 4800 cells and per-cell/row strings inside the timed loop; headless present scratch is ~64 KiB/frame. Its ~1.025 GB cumulative allocation traffic is **not** a 1 GB retained/peak/PSS footprint. `max_loaded=380` within cap MAX_MESSAGES400+PAGE_SIZE60; not whole history resident. Capture and synthetic headless present are harness costs, not a product patch.
- `scroll` 403 fixed commands, conditional frames, no per-step capture: ~6.38 ms CPU/command, 54.5 MB measured-thread cumulative Rust churn. Better source-attribution control than `scroll_all`.
- `stream` 22,507 events, 51.594 s CPU and ~118 MB measured-thread allocation churn, 8.31 MB kept; `store_stream` same event count/0.403 s but different listener/thread/harness (55 measured-thread and 110,734 all-thread allocations, 16.28 MB all-thread churn). This is a strong reason to inspect TUI display/update path, **not** direct subtraction or release CPU attribution. `decode_events` is separate 20k fixture, not same exact stream.
- `tool_stream` 200 updates / 2.005 s CPU, 17.46 MB cumulative Rust churn but 27.7 KB kept. Sampled native malloc peak 173,760 B, not native whole process RSS. Exact before/after output and relevant ordinary/sibling controls needed for any proposed product change.

## Separate allocation-site runs

`OPENCODE_PERF_SITES=N` samples every Nth measured-thread Rust allocation and prints the top approximate call-path shares. These are allocation *frequency* percentages, not bytes, CPU, native allocator traffic, exhaustive stacks or time attribution. Sampling overhead changes timing/memory; no comparison to normal runs. Raw logs contain the exact site symbols. All three PASS same artifact.

### stream-sites256 — `stream-sites256-stream/run.log` SHA `d6c1498af4c9ba23801f07089f9a0d23c79e7d0e7babced3c3515a5c8de7a7ba`

```text
PERF-SITE  14.6% opencode_tui::routes::session::find_view::feed_prefixed <- <opentui::widget::markdown::Markdown>::write_prose
PERF-SITE  11.0% opencode_tui::routes::session::find_view::feed_prefixed <- <opentui::widget::markdown::Markdown>::update_list
PERF-SITE  10.5% opencode_tui::routes::session::find_view::feed_prefixed <- <opentui::style::EncodedSpans>::new
PERF-SITE   6.9% opencode_tui::routes::session::find_view::feed_prefixed <- <opentui::native::markdown::MarkdownDoc>::read_leaf
PERF-SITE   4.3% opencode_tui::tabs::paint::draw_chars::<core::str::iter::Chars, <opencode_tui::tabs::marquee::Title>::draw<<opencode_tui::tabs::strip::Strip as opentui::widget::custom::Component>::paint::{closure#3}>::{closure#1}> <- <opentui::native::record::Recorder>::push
PERF-SITE   3.8% <opencode_tui::frame::ring::Way>::answer <- <u8 as <[_]>::to_vec_in::ConvertVec>::to_vec::<alloc::alloc::Global>
PERF-SITE   3.6% <opencode_plugin_abi::Changed as core::clone::Clone>::clone <- <(alloc::string::String, alloc::string::String) as core::clone::Clone>::clone
PERF-SITE   3.4% opencode_tui::routes::session::find_view::feed_prefixed <- <opentui::widget::Element>::insert
PERF-SITE   3.3% opencode_tui::routes::session::find_view::feed_prefixed <- <opentui::widget::content::Content as core::convert::From<&str>>::from
PERF-SITE   2.7% ? <- <opentui::widget::Callbacks<opentui::layout::Rect>>::emit
PERF-SITE   2.7% opencode_tui::routes::session::find_view::feed_prefixed <- opentui::widget::build::<opentui::widget::view::ViewInner, opentui::native::node::NodeKind, <opentui::widget::view::View>::new::{closure#0}>
PERF-SITE   2.5% <opencode_plugin::contain::Stats>::close <- <opencode_plugin::contain::Stats>::close
PERF-SITE   2.5% <opencode_plugin_abi::Changed as core::clone::Clone>::clone <- <(alloc::string::String, alloc::string::String) as <[_]>::to_vec_in::ConvertVec>::to_vec::<alloc::alloc::Global>
PERF-SITE   2.4% <opencode_tui::tabs::strip::Strip as opentui::widget::custom::Component>::paint <- <opentui::native::record::Recorder>::push
PERF-SITE   2.4% opencode_tui::routes::session::find_view::feed_prefixed <- opentui::widget::build::<opentui::widget::text::TextInner, opentui::native::node::NodeKind, <opentui::widget::text::Text>::new<&str>::{closure#0}>
```

### tool-sites128 — `tool-sites128-tool_stream/run.log` SHA `9472e6bb2127d05ae05e4bc80da76ad1fd88fd1fe845689afb10145fff1c4793`

```text
PERF-SITE  12.8% <opencode_tui::routes::session::tools::shell::Shell>::update <- <opencode_tui::routes::session::tools::shell::Shell>::update
PERF-SITE   9.0% <opencode_plugin::Entry>::plugin_key <- <opencode_plugin::Entry>::plugin_key
PERF-SITE   7.5% <opencode_tui::routes::session::messages::list::Toggles>::details <- <opencode_tui::routes::session::messages::list::Toggles>::details
PERF-SITE   5.3% <opencode_tui::routes::session::tools::shell::Shell>::update <- <u8 as <[_]>::to_vec_in::ConvertVec>::to_vec::<alloc::alloc::Global>
PERF-SITE   5.1% opencode_tui::routes::session::tools::generic::summary <- opencode_tui::routes::session::tools::generic::summary
PERF-SITE   4.7% <opencode_plugin::Registry>::entries::{closure#0} <- <opencode_plugin::Registry>::entries::{closure#0}
PERF-SITE   4.5% <opencode_plugin_abi::Changed as core::clone::Clone>::clone <- <(alloc::string::String, alloc::string::String) as core::clone::Clone>::clone
PERF-SITE   3.7% opencode_tui::routes::session::shell_output::collapse_command <- <u8 as <[_]>::to_vec_in::ConvertVec>::to_vec::<alloc::alloc::Global>
PERF-SITE   3.5% <opencode_tui::routes::session::grouping::Exploration>::label <- <u64 as core::fmt::Display>::fmt
PERF-SITE   3.3% <opencode_plugin::contain::Monitor>::account <- <opencode_plugin::contain::Monitor>::account
PERF-SITE   3.1% <opencode_tui::routes::session::tools::dispatch::Inline>::with_error <- <opencode_tui::routes::session::tools::dispatch::Inline>::with_error
PERF-SITE   3.1% <opencode_tui::routes::session::tools::dispatch::Inline>::with_error <- <u8 as <[_]>::to_vec_in::ConvertVec>::to_vec::<alloc::alloc::Global>
PERF-SITE   2.9% <opencode_tui::routes::session::grouping::Exploration>::label <- <u8 as <[_]>::to_vec_in::ConvertVec>::to_vec::<alloc::alloc::Global>
PERF-SITE   2.9% opencode_tui::routes::session::tools::dispatch::path_formatter <- opencode_tui::routes::session::tools::dispatch::path_formatter
PERF-SITE   2.6% <opencode_tui::routes::session::grouping::Exploration>::label <- <opencode_tui::routes::session::grouping::Exploration>::label
```

### scroll-sites512 — `scroll-sites512-scroll/run.log` SHA `61cbedaafe339d22015e07491a29ac05da3d6cbd9d8f95df39bdf8c587252a95`

```text
PERF-SITE   8.7% ? <- <opentui::native::editor::SyntaxStyle>::capture_group
PERF-SITE   5.0% opencode_ui::markdown::view_without_hook <- <opentui::widget::markdown::MarkdownStyles>::register
PERF-SITE   4.7% ? <- <opentui::native::context::Context>::group_set
PERF-SITE   4.7% opencode_tui::routes::session::find_view::feed_prefixed <- <opentui::widget::markdown::Markdown>::write_prose
PERF-SITE   3.7% ? <- <opentui::syntax::CaptureSets>::runs::<<opentui::widget::code::CodeInner>::show::{closure#0}>
PERF-SITE   3.5% opencode_ui::markdown::view_without_hook <- <str>::to_lowercase
PERF-SITE   3.2% opencode_tui::routes::session::find_view::feed_prefixed <- <opentui::native::markdown::MarkdownDoc>::read_leaf
PERF-SITE   3.0% <opencode_tui::routes::session::messages::assistant::TextPart>::show <- <str>::to_lowercase
PERF-SITE   3.0% ? <- opentui::syntax::highlight::named_ranges::{closure#0}
PERF-SITE   3.0% opencode_tui::routes::session::find_view::feed_prefixed <- <opentui::style::EncodedSpans>::new
PERF-SITE   2.7% ? <- <opentui::native::editor::SyntaxStyle>::register_capture
PERF-SITE   2.5% opencode_tui::routes::session::find_view::feed_prefixed <- <opentui::widget::markdown::Markdown>::update_list
PERF-SITE   2.0% opencode_tui::routes::session::find_view::feed_prefixed <- <opentui::input::keymap::Shortcut>::parse
PERF-SITE   2.0% opencode_tui::routes::session::find_view::feed_prefixed <- <opentui::widget::content::Content as core::convert::From<&str>>::from
PERF-SITE   1.5% <opencode_tui::routes::session::grouping::GroupView>::new <- <opentui::widget::Callbacks<opentui::layout::Rect>>::add::<<opencode_tui::routes::session::grouping::GroupView>::new::{closure#1}>
```

### Source-linked interpretation and planned peer routes

1. Stream: ~54.8% reported frequency in `routes/session/find_view.rs::feed_prefixed` via `Markdown::{write_prose,update_list}`, `EncodedSpans::new`, `MarkdownDoc::read_leaf`, `Element::insert`, Content and child builds. In actual `messages/assistant.rs::TextPart::show`, raw prefix is certified; `feed_prefixed` invokes `append(&text[len..])` or full `set_markdown(text)` fallback. `messages/list.rs` already has fine-grained sole-text append eligibility and deliberately refreshes siblings where claims/media/permissions/headings require it. No naive skip of repaint/claims. Much work lies in pinned OpenTUI: do not change pin/native external library/ABI. Seek app-local unnecessary work only with complete semantics and source+native tests. `tabs::paint::draw_chars`→Recorder::push 4.3% and `Strip::paint`→Recorder::push 2.4% suggest batching actual title paint records where exact visual equivalence can be proven. `frame::ring::Way::answer` 3.8% and ABI Changed clone (3.6% tuple +2.5% Vec tuple) also visible, but do not assume protocol/harness attribution or change ABI. `plugins/host.rs::changed` already refills reusable batch; follow its consumers before proposing ownership change.
2. Tool: `tools/shell.rs::Shell::update` (12.8% direct +5.3% Vec copy) actual stable sibling path, constructs shell/id/directory/workdir and expanded key each time with text reuse already present. `tools/dispatch.rs::Props::output_is` uses `joined_is` over parts rather than joining; repeated large compare is a *hypothesis* only (audit actual producer/identity, no shortcut on arbitrary rendered/status/error/permission/location changes). `Call::reuse_text` already avoids some full string clones. `plugin::Entry::plugin_key` 9.0% and `Registry::entries` 4.7%; `plugins/host.rs::Reader::info` currently counts failed status through `entries().iter()` and creates full owned Vec; audit actual read producer and status/order/monitor behavior (do not change ABI). `messages/list.rs::Toggles::details` formats key each call (7.5% frequency), grouping label and Inline error summary paths also visible. Prefer shared invariants and meaningful CPU/heap improvement, not tiny key changes as quota filler; peer coordinator assigning nonoverlap.
3. Scroll: repeated `SyntaxStyle::capture_group`, `MarkdownStyles::register`, `Context::group_set`, `CaptureSets::runs`, `ui/markdown.rs::view_without_hook` lowercase and `TextPart::show` lowercase are mount/style/syntax leads. Preserve theme/style scope, token/language/width, context/revision lifetimes and pinned dependency. Native internals distinct from in-zone app call overhead. Do not claim allocation site frequency is release CPU or fix all these paths in one patch.

## Raw evidence manifest

Relative to `<profile-directory>`, SHA256:
- `normal-decode_events/run.log` `4735615e120f9ff1e9d4ffe342fb0796aec7ab8685dff3eb6e6d4e4086d977d2`
- `normal-jump_home_end/run.log` `7d5aae946220267360dd87280a0130b95efffa32cc2ccfdf008578fe45d59a44`
- `normal-open_long/run.log` `c30c9872906f2679ddcb1ec63a6dcff9a4bc3093287d69a85fd1bdb6640696d7`
- `normal-page_back/run.log` `a674110b6dd621b5e3d10a53dd3e74c80f8aa494b2479244545cefa8478b11b1`
- `normal-scroll/run.log` `3c9b473d1a01c4cdf911f69bcb4c2db51ba9a5c4c980748f10489149ade832a7`
- `normal-scroll_all/run.log` `fd7bf055a21e2b69cb9ff0abd511e9fce8cd1d4c114a6ad0c31b17cd2130d100`
- `normal-store_stream/run.log` `88ec0cbf1800fa5a2134757d3454f01d1da3c78dfe4ce181bfb9adb175311664`
- `normal-stream/run.log` `b21eee9b908b574796ad78fbc9bc8c54f45437c1aeb8cdb408efab304f4aa9cf`
- `normal-tool_stream/run.log` `befebf53a2106a57b7b4875dd2ffc2a7e9da0851d03b5bab098e072c2197ef41`
- `scroll-sites512-scroll/run.log` `61cbedaafe339d22015e07491a29ac05da3d6cbd9d8f95df39bdf8c587252a95`
- `stream-sites256-stream/run.log` `d6c1498af4c9ba23801f07089f9a0d23c79e7d0e7babced3c3515a5c8de7a7ba`
- `tool-sites128-tool_stream/run.log` `9472e6bb2127d05ae05e4bc80da76ad1fd88fd1fe845689afb10145fff1c4793`
- `normal-results.json` `e3eca8d0b0dff2fd454b55b1e01c04b886e0e08288eb89d306682fef7bf5e05c`
- `normal-verified-results.json` `8749ce408c11c55c57c59d5170b6a84c2fa3052dca6334cc4f9b074faf9da0d5`
- `scroll-sites512-results.json` `70cdab226760691d594769a4b53bb0626df30f6aa1f18467887a8ba24db92c34`
- `stream-sites256-results.json` `e55f9d3d06eadc372585a103a8aa8b9e2e615e4ee59e7473c04c2d7e4152dae1`
- `tool-sites128-results.json` `476f95bc32b858ef624099c05a40b01ce41f30d2b0f4d3f19851575081ef67ff`
- `normalize-normal.py` `21cc339db5ebbb4cf7038a9e133a9710720b61a83b6202fea7701249d683d89d`
- `run-profile-initial.py` `ef145d1d840ad703569a8abf135ea3d6434b6216b7b00a388e9e14e68ef8aaab`
- `run-profile.py` `39a0f4ffd581bce2a08e93190405a3c5d6f6e5a08e02c704c0673a1b3303a46b`
- `integration-build-resources.log` `e03c2143024531321aded80b5989385db790385b1d503ca05610263c28e38fe6`
- `integration-build.log` `2094f8324f8b090576ac545d2e99526280bb771eab9f6a98877b82abcaf9bf03`

No product source changes. No acceptance/patch number. HOLD on speculative sparse Open, CONTENT gate and once-dispatch Open remains final; separate reports preserved. Source audit next, no compile or link without coordinator grant.

## Interpretation additions
Separate raw allocation-site runs sample Rust allocation frequency, not allocated bytes or CPU time. The current TestApp::new headless fixture lacks OSC8; pinned OpenTUI host-writes path is selected without the hyperlink capability, and setting process environment FORCE_HYPERLINK cannot change this fixture. A real hyperlink-capable fixture needs the explicit pinned TestApp::with_hyperlinks setup and a separate build. This is a capability sensitivity question, not a product optimization. No pin, vendor or capability changes were made.
The archived scripts below are portable, path-parameterized copies of the measured runner/normalizer, not byte-identical to the raw execution scripts whose hashes are listed above. Use PROTEUS_TUI_SOURCE and PROTEUS_PROFILE_OUT for isolated fixture paths. Native test output is unoptimized and not release timing.
