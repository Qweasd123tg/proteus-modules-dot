# Worker SDK: validate and emit one manifest snapshot per export

The SDK validates and emits the same manifest at initialization. Later
dispatch retains the bound export and its immutable contract authority, not
the full manifest. It still checks every requested method before invoking
the worker. The stable slot/module ordering and wire format are unchanged.

Use `git apply sdk-manifest-once.patch` in Core
`550603155239238fdf73777d53d77f327d1e7a71`.

Run `cargo test --locked -p proteus-module-sdk`. The new loopback worker test
observes two exports, deliberately out-of-order binding input, multiple
successful invocations, and an unsupported method. It checks one manifest
read per export and the exact sorted handshake data. No timing or memory
benchmark.
