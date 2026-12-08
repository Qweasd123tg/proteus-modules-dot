# External Echo starter: source and build

The Rust implementation is the public MIT-licensed Proteus Core example
`examples/modules/rust-tool/src/main.rs` at Core commit
`058bf7ffea5f9e2a661028f47318dd9da84c7d3b`, Git blob
`c0e77fe9972fbe38122360baa214c69419fda7ac`.

This Linux x86_64 development binary was built from that unchanged standalone
project with Rust 1.95.0 and `cargo build --locked -j 2`. Its Cargo.lock
pins the public SDK to `59da60a35929b6ab73550ee39c4f07f3bfa513a1`.
Cargo.lock SHA-256: `d4ebcfad68def8ba2f98d0b71718f1ec8476cf88117123b03aef2399d3f056a9`.
Binary SHA-256: `fa4641c99e3ee9532d8724663343a6dfa4ad44e6d364178e651efc8926683fcc`.
Build receipt: proteus-modules-dot commit `c479cf15fad4c28cb1af8b9fc53b1449cbbf2cca`,
`p9-delivery/pr20-stock-echo-sdk/README.md`.

This is a local development artifact, not a signed release. The copy of
LICENSE delivered by the packager matches the Core project's license bytes.
