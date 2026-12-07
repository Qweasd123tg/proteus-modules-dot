# P9 / PR22 — keep build pins separate from the Portable source set

**Source compatibility finding, not a Portable receipt.** Do not replace all
three Cargo Git pins with the packaged Core revision just to make the numbers
equal. The official Portable composes four independently built components.
Cargo dependency revisions and packaged source revisions answer different
questions.

| Source | Clean candidate input |
| --- | --- |
| Core | A commit whose tree is the exact selected architecture-patch tree. |
| Desktop | Start from `85bfbe765abe8c43f08b4ad76935e7a767fe5012`. Record the new Core commit in `repositories.json` (`harness.rev`) on a clean Desktop commit; retain its existing lock/contract pin `52222101f566875c8ca102a522130fa172d3bede` unless a tested consumer change requires a new one. |
| Modules | `83d532b72a8c0fbfa5af44930242f2a7ec94e7ec` with its own locked SDK. |
| Desktop Extensions | `f810494c64b658333c33f3bcc50181e1c7ec3a16` with its own lock. |

This is the minimal source-set change for a new Core candidate, **not** a
claim that every standalone Desktop patch in the branch is included. If taking
additional patches, record their exact resulting trees and test the resulting
Portable.

## Concrete reason not to repin blindly

[The exact Modules worker source](https://github.com/Proteus-harness/Proteus-modules/blob/83d532b72a8c0fbfa5af44930242f2a7ec94e7ec/storage/session-storage/src/service.rs#L211-L370)
matches `SessionStorageRequest` exhaustively. Its locked version of the type
does not contain `ReadDisplayTail`; the candidate Core contracts do. Compiling
that Modules source against the new enum rather than its own lock would require
a corresponding match arm first. This is a source-level finding, **not** an
observed compiler invocation. Wire compatibility is different: Core only uses
this optional request when the worker advertises `display_tail`; the ordinary
legacy route remains available.

The Core integration tree `8271e6da61c413bea6e78b948480b524de7928eb`
already ran [7 native session read scenarios](https://github.com/Qweasd123tg/proteus-modules-dot/blob/d836ebe46b0c92cf0f847be787f1bfafd6288b95/p8-applications/pr17-shared-session-read-address/native.json)
with a real older JSONL worker with no `display_tail` support, including cold
resume and history read after a turn. That worker is the exact fixture SHA
`9009daf701a26b1268f14de3fafc283725f29fb02129bb9e2aefce78a97b6199`,
not proof that the independently pinned Modules 83d532b7 binary or final
archive has been exercised. The later combined Core tree
`91cfc67c8df4f1a4de497ee5334f334363d4ac31` has unchanged contracts, SDK and
Cargo.lock blobs; the cited 7 tests remain attributed to `8271e6da`.

## Acceptance boundary

Use the official Desktop release source check on clean pinned inputs, package
each component with its committed lock, then run the official archive smoke
and the installed external-module check against the archived Core. Verify the
source manifest, archive hash, and the report for those exact bytes. A local
build that merely points Desktop at an old standalone Core executable is not
this test. No change to main/default, no CI, no release or native window.

### Packaging command on the prepared build machine

The packaging checkout must be clean too. For a local unpushed Core commit,
use explicit source paths; `release.py prepare` fetches the pinned revision
from its configured origin and is for remotely available pins.

```sh
export PROTEUS_HARNESS_SOURCE=/path/to/clean/core
export PROTEUS_MODULES_SOURCE=/path/to/clean/modules
export PROTEUS_EXTENSIONS_SOURCE=/path/to/clean/extensions
python3 scripts/release.py check &&
python3 scripts/portable.py --full &&
python3 scripts/release.py smoke
```

Physical package inputs still do cross a source boundary: the packager copies
five hook SDK files from Core. All five match the hashes in the exact
[Modules SDK manifest](https://github.com/Proteus-harness/Proteus-modules/blob/83d532b72a8c0fbfa5af44930242f2a7ec94e7ec/hook/claude-command-hooks/sdk-pin.json)
(blob `80f9feace4d6d533a71fdd383dd2190d7e175c65`), in both Core trees above:

| File under Core `examples/modules/hook-process` | SHA-256 |
| --- | --- |
| worker.mjs | `731299aafcb7cf2745c1d77e0da6287b2a3a79d612df3d572e32c33b84a4d4c2` |
| hooks.mjs | `692a956bd033d69d83bf40eb855ef6cc6406b3d831db58edc44fb4de0d69c94f` |
| ports.mjs | `bd0c2cd8ebde2421f4be474c82369a10714b6a30e09ad945d728d563ab42a543` |
| command.mjs | `b1448479b537280bd2f9bae060bbe7c2328e144945cd140f0a31a2857639eee9` |
| validation.mjs | `14dd7139012f84140edff1804c2d5325d0b0c0168471c7a3d9e221b141e4149c` |

No clean coordinated Portable has been built or exercised from these inputs.
