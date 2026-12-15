# ARCH194 Build — one owner of the installed model preset field (#0951)

**READY for exact source application and fixture checks.** Native delivery and the legacy OpenCode metadata writer both used the common installed-module constructor, then added `model_connections` to its result separately. The constructor now owns that optional field as well. The caller still controls the existing distinction: native packages without presets omit the field; the legacy OpenCode writer still records an explicit empty array even when it has no creation presets. Nonempty arrays keep their author's order, exact JSON shape, Unicode text and position after SHA-256. No new dependency, manifest parser or source/installation authority.

Build **+8/−8**, test and runtime lines unchanged. Existing source-package parsing, author-preset validation, artifact records, `--no-build` verification, SHA-256 of the actual staged executable, independent ZIP publication, live install exceptions/rollback and standalone code loading are not changed. There is no speed or RAM claim.

## Exact inputs and artifacts

Modules current `458f6676df60cb37ca96cb73087d5f68fe77c7db`; pristine `f5ac48a1ead6cc7e316a0a8af64f5d9044b41860`. Dot `cc36bacf43c6696d8f83e63dd7bf72949b1bf661` through #0945, with all **200 canonical Modules predecessors** applied and checked. Desktop `79d696480e825f2f0c97019085c9fc58bfaeb492` and Core `8228ee1cfdbc733af0ed0afd9180aa4400d1eaf1` untouched; no pin changes.

| Input | Patch / SHA-256 | Before tree | After tree |
|---|---|---|---|
| Current | `build-one-installed-preset-field.patch` / `3beed5b56181d28e57978a5e18a9cd4d85d85bb878b4ecfa92411c2e0e12c650` | `dcdbeba2ec3362cc1d4a130d8a35e7b8c01bf634` | `c71eefef42d5d3de1c8c1697c93b8fd80a4abe11` |
| Full archive | Same main patch | `15ed13ab59749aef9b1eb709721c39bd8fff863f` | `fd2d98984eaab13ee4cad005dae0aec44f9a80cc` |
| Pristine | `build-one-installed-preset-field-old-stock.patch` / `08295114861b5b8bff9ea2f1ff4dd44467bcb7fa3818e9e5ff3b4c67c7d306dc` | `ad0bb0adfe25818db4d2ce3a698869889de3d700` | `1e9ea88902da644d941a1ffd949098d908c0c1fc` |

One variant per lineage; pristine patch has exact old blob headers. Checked forward/reverse, double-apply refusal, all parent ledger result trees, and whole reverse through 200 predecessors exactly back to pristine.

## Verification

* **26/26** existing Python tests on current and archive, **25/25** on pristine. The later pre-existing failure/atomic replacement test is not in pristine; no candidate test removed or skipped. Both Python 3.12.16 and 3.13.5, AB and BA orders, 24 runs with clean narrow overlays. Native tests include loading the install helper by filename in an isolated Python subprocess with detached JSON-only input. They do not run the OpenCode adapter.
* **36 cases per run, 12 A/B pair comparisons**, with exact trace/receipt/container bytes, ordered fields, observed digest stages, errors, permissions, output paths, previous bytes and rollback. Covers native `--install`, `--bundle`, `--output`, with existing `--no-build` artifact records, and the legacy metadata writer. 13 successes, 23 refusals, 39 observed hash phases and 17 receipt/ZIP publication or rollback replace calls per run. Repeated and missing presets, explicit empties, order and localized metadata, invalid auth declaration, missing executable, bad indexed bytes, changed staged bytes and failed publication all keep their previous meaning. Synthetic inert binary contents, real staging, digest, JSON, ZIP and rename operations. No subprocess builds allowed in this witness.
* Three independent mutations caught on both interpreters: emitting `null` for missing native presets, dropping the explicitly empty legacy array, and reversing the author's preset order. The fixture uses UTF-8 JSONL with physical LF separators; its Unicode text includes U+2028.

No Node/npm call, dependency download, broad build, live provider/model call, full Portable or remote changes. This does not expand the installed manifest ABI or prove a newly compiled runtime.
