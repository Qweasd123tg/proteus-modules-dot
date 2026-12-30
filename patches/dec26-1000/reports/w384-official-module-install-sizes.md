# W384 — размеры реальных официальных пакетов для установки Desktop

Source-only finding; не production patch и не измерение PSS. Desktop HEAD 6331eedde761bc4dedee33b99cf667b1d56933be, packages.rs 0ee78f1832, prebuilt.rs 496107a1, install/component.rs a1ab6777 (root AGENTS checked). В release_module выбираются только bin/proteus-{id}-module и share/modules/{id}/...; все выбранные файлы сейчас в Contents как owned Vec<u8> до staging/validate. 128MiB — верхний MAX_BYTES, не наблюдаемая память.

Public official [Proteus v0.2.0 release](https://github.com/Proteus-harness/Proteus-desktop/releases/tag/v0.2.0), asset Proteus-0.2.0-linux-x86_64.tar.gz 174092102 bytes. Streamed listing only, no archive retained/extracted or executed. SHA-256 actual stream ae1eb3d8b75dd2c0dbab9c646b590ab35c40840f737db6aecf2aee52f8e8c64e matches official asset digest. 405 tar entries. Exact raw regular file sizes:

| Module | Executable bytes | Selected regular bytes | Files | module.json bytes |
|---|---:|---:|---:|---:|
| file-tools | 9807824 | 9809134 | 3 | 242 |
| model-pack | 17149344 | 17174616 | 4 | 4132 |
| rg-search | 9777408 | 9778766 | 3 | 290 |
| git-tools | 9648416 | 9649723 | 3 | 239 |
| skill-pack | 9787384 | 9788742 | 3 | 290 |
| web-fetch | 13924632 | 13938072 | 5 | 239 |
| session-storage | 18466064 | 18467397 | 3 | 265 |

These are release sizes, not predicted RAM totals. Theoretical requested allocation avoided by staging only executable: 9.35MiB file-tools, 16.36MiB model-pack; still need measured PssAnon/HWM CPU/IO on actual installer path. Scope Desktop official component install only, no edit of storage/model modules themselves. No change to verified cached download reads.

Safe design candidate: only exact selected native binary above threshold (e.g. >=8MiB) through same PackageReader normalized path, duplicates, MAX_FILES/MAX_BYTES, type/mode/size+1 bounds; write numbered private NamedTempFile under same-filesystem locations.modules TempDir without using untrusted path. All archive iteration remains complete and error precedence unchanged. Keep manifest and resource Vec via old route and existing Contents::text generic API. After complete successful tar read, same manifest id/version/exports/command+digest checks; sorted install order with binary persist/rename in private staging, original permission mask, actual staged file SHA256/is_file/executable verification, existing publication lock/atomic semantics and RAII cleanup. Bundled source snapshot must be copied now, never lazy reread mutable source. 
Minimum real fixture: actual packages.rs standalone with exact root pinned anyhow1.0.104, flate2 1.1.10, tar0.4.46 default-features=false, zip2.4.2 default-features=false+deflate, tempfile3.27.0, uuid1.28.0+v4. sha2 actual root0.10.9, serde_json1.0.152 preserve_order for synthetic manifest/digest assertions. Deterministic synthetic binaries exact verified lengths, selected module.json/resource and unrelated siblings, malformed traversal/links/duplicates/truncation/oversize/path conflicts and digest/mode/old install/atomic cases. No product code yet; full native component verification needed. HOLD.