# Extensions: a renderer-only SDK build without the HTTP client

Base: `Proteus-harness/Proteus-desktop-extensions@07f720d79d65b7506b7b48510107ed63abe0e315`.

**Remove:** the standalone JSON/SVG renderer used to link the SDK's HTTP client and construct its agent even though it consumes only the inputs supplied over the extension protocol. It now selects the same SDK without default features. The transport and Analytics are built together under the default `http-api` feature; HTTP methods, error formatting and request validation are moved, not rewritten. The conversation-reader example declares that feature explicitly.

**Keep:** all other workspace SDK consumers retain existing defaults. The SDK still handles Hello, screen content and preference state the same way. This patch does not alter the extension manifest, `dependencies.core`, activation policy, token delivery, authorization or UI/wire schema. A mixed Cargo build can unify the features and still include HTTP for this binary. The size results are for the standalone selected ZIP only, not the combined Desktop distribution or RSS.

**Verify:** the existing `python package.py --package json-render --output DIR` built both release ZIPs. The selected Cargo graph dropped `ureq` and `ureq-proto`; the combined JSON Render + Usage graph still contains them. Renderer executable 1,102,920 → 877,624 B; ZIP 525,120 → 428,185 B. Four exact native frames (JSON, SVG, invalid content, preview) and byte-identical runtime manifest across both archived releases. Usage retained all three exact native frames from the synthetic HTTP service, and its SDK defaults include HTTP. The SDK ran its separate default/no-default suites and the renderer ran independently in lean mode.
