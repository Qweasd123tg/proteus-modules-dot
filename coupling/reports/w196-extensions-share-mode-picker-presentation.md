# W196 — Mode derives one optional behavior selector

Upstream: Proteus-harness/Proteus-desktop-extensions, main 35aa975ae63bb1ff26965671550e1d261833e2eb (remote HEAD checked). Deduplicated through Dot 0373d9acf0e2344dfda13c2999e03207623fb154. #0099 shares option labels; #0247/#0768 scope and reset demo choices. This patch does neither. Only packages/mode/src/main.rs, no SDK/manifest change.

Previously the render path resolved behavior options and the effective/current setting independently, even when no selector existed. It reconstructed the pair for the popup, and separately chose the badge title. The selector now yields either nothing or its options together with its effective selection; both surfaces consume that single projection. Missing, malformed or baseline-only options do not read the pending behavior value. Permission selection and all action handling, visibility and authority rules are unchanged.

Checks:
- Forward + reverse git apply checks on stock/candidate; rustfmt, strict rustc and **8/8 package unit tests** each side on the stock pinned SDK.
- **432** paired actual native protocol-4 Mode sessions over stdin/stdout; all **2,556 frames** byte-identical (stream SHA256 55a76e52921197d1486aa6d55db11defed9a0b52da2bf97cfbb99b0c66ce7155). An independent oracle asserts badge title/face/secondary line/hidden and popup selector order and selected options, with/without actual pending actions. Includes missing, empty, default-only, malformed, duplicate and named options; missing/empty/full permission; unknown and null current values; 288 hidden/baseline and 144 displayed cases.
- Separate instrumented executables: across 16 badge + 16 popup renders, behavior-value resolutions went **32→0** for an absent or baseline-only selector; **32→32** for an advertised alternative. This is work eliminated on those paths, not a GUI/RSS/FPS claim. No real provider, Core or window was required.
