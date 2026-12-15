# ARCH199 · Desktop #0977 · Resolve the selected catalog package once

The installer already refreshes the selected (id, kind) against its immutable
catalog snapshot. The build path used to resolve the same pair again in the
same snapshot. Now the builder receives only the chosen SourcePackage and
the revision it needs, not the whole catalog and a second selection.

Installation and source download share the same private identity lookup,
and install/download/Git export share the same full hexadecimal Git revision
predicate (40 or 64 bytes). This leaves the existing entry match order,
artifact validation, error text and ordering, snapshot revision, official
prebuilt preference, and plain-package handling in their original owners.
No new public type, setting, dependency or I/O step.

**−10 product lines** (+26/−36) and **−317 product bytes**. Seven added fixture
lines exercise the narrower build input; the complete patch is net −3 lines.

## Patch verification

Current Desktop: f00a3739aebe3b2aed6db43e5212dc491823747b.
Historical Desktop: 8814d334d39484e34da734d324d1e34ff415cc53.
Published Dot base: 6cdc6eedf51cc976f278d8a9207d2157215260b3, through #0975.

| Route | Before tree | After tree |
|---|---|---|
| Current | 6e0ab12e796228dfbeffaa7728c5f3c81f2379b0 | a90e40e21e45d792178304b604e6efea66a1f9e7 |
| Pristine historical | b7e3b625a3a151f6c00b9c3ae013cd2a61c04b64 | 4aa585420923dd07e4f4721008611456ce4dd8be |
| Historical + 125 patches | e7bfbd3ccdd0b4e283e4ef0c0eeb8349251d4418 | 58a01f256fe2d99681e746e05d8fa2ecd5c07e96 |

Strict apply, whitespace verification and reverse passed in all three trees.
Reversing the 125 preceding patches restored the exact pristine tree.
Patch SHA-256: 32b1e08de0461554632a0b09507b0157d344326dbc8e76509b1ed29833fced9b.

## Native A/B and limits

On current Desktop source, Rust 1.100.1 ran 22/22 tests on each side. The tests
used actual local Git 2.56.1 (file transport only), URL parsing, catalog schema,
source export and publication, build execution, and download. The harness
also compiled the exact entry/route-selection prefix of the installer. It
verified old menu selection against a refreshed snapshot, same ID/different
kind refusal, plain-package selection, boundary-length and invalid revision
inputs, and artifact-first diagnostics. The 12-row comparison matched:
7a3ad182408e35b7904fa30134b4e06398abbbe1e5c23060f719bcf8a9210017.

The scope ends at the file-routing/build boundary. Benign fixture archives
are read in the harness by Python zipfile, not Desktop's ZIP parser.
The real builder's artifact path checks, command/output handling and call
into the unmodified ZIP parser are preserved verbatim, as is the parser
source. No live install, official prebuilt download, skills discovery, real
provider, full Desktop build, or GPUI run. Skill document tests use the
unchanged frontmatter splitter; indexed fixtures never enter fallback
discovery. Historical variants have exact apply/reverse evidence, not
independent native runs.
