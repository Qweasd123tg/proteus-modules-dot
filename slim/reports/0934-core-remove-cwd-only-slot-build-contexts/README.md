# ARCH192 Core #0934 — remove context bags from CWD-only slot factories

Core current `438d692256c7ba7816752ce707d71127a6ceed73`; Dot
`541a97c970bb9230f2afdb3627871a924d88853d` through #0928.

**Apply one file, not both**:

| Candidate | Required source preimage | SHA-256 | Net source |
|---|---|---|---:|
| `candidate.patch` | #0928 is absent (including original current Core) | `fcd4c505a842602a3a76633b99d8a39541ed61c78fb3eb90097af94b68ecce0c` | −23 |
| `after-0928.patch` | #0928 is already applied (including the full series) | `0acfc6d0f47133c3cdb62b4410e412f3fd715d118101559ac1843e6066810a5d` | −19 |

The alternatives are the same behavioral change. #0928 already shortened the
old storage build-context literal, so the affected hunk's preimage differs.
The exact alternate is mutually exclusive with the direct patch, not another
numbered change. Once #0542 is part of an archived stack, apply #0934 after
it: #0542's import hunk uses the removed PolicyBuildContext spelling as
textual context. No functional dependency implied by that order.

## What disappeared

Policy needed only a workspace path. Its single-field private
`PolicyBuildContext` and crate-only re-export are gone. Storage needed the
same single input, but the old bootstrap wrapper constructed a broad
`ModuleBuildContext` with a config reference and unused context providers
only to call a sole storage constructor. Ordinary registry construction also
passed that unrelated context. Both now call one module-slot owner with
`(module ID, cwd)`. The existing public `build_session_storage` signature
remains intact as a compatibility delegate. Context-bearing hooks and workflow
keep their own existing context.

Slot lookup and admitted export selection, slot/contract/config authority,
process factories, policy default/rejection, and order (policy, workflow,
storage) are unchanged. Resume still prefers injected storage, then the named
slot from an in-hand catalogue, then the existing configured resolver; the
actual session is opened and bound only after storage construction succeeds.
No public slot, wire/default permissions, isolation, storage durability or
cancellation changes. No application-wide performance claim.

## Strict tree evidence

22 checkout-free Git tree pairs. Candidate-only and full
apply/reverse trees recover exactly under strict whitespace. Both insertion
orders are exercised when prior textual hunks permit; archive/pending are
normal append/reverse with the applicable predecessor. Applying the wrong
variant is checked to fail at three boundary trees. No #0631 in the exact
87-Core-patch archive; optional HBO historical check remains separate.

| Input | Before | After |
|---|---|---|
| historical stock | `7e4105b1da86c30c3c30a412655f1aa1198f7faf` | `9c851485044ad3da5ba4a539074a439e005a110d` |
| current stock | `7b87982e7c0ffe4a26130b460ee4e1d23c0de52b` | `b85f79e5b5d5e3fd6f56c5cd4ac521e019c7aef5` |
| current +#0928 only | `eaf725b84a07fa66713dbdb8e08d8a34129cc300` | `a4711a770723907fc24f3b96400629da2f2749cb` |
| historical +87 | `f1ea4bcdc090dc5242df3b2ea86c2946803f3a9c` | `9c5329858905a51a0f082dc0562bf8b3c33dbb65` |
| current +23 pending | `071e3355b83b0d1864513303ebc07600793d47c9` | `2f08e742120042dcb18b4839bb4b60b902c654a1` |

`equal-untouched-program.tsv` independently pins admission, validated slot
entry rules, process policy/storage factories, unchanged workflow construction
and the rest of registry/resume behavior. Receipts identify every byte passed
to the narrow native compiler.

## Focused native evidence

4/4 tests per run on 10 variants (five A/B pairs), 309 observations per run,
79,385 bytes, **1,545 paired byte-exact outcomes**. Normalized trace SHA-256
`37100857aff3cf78e506d61a8c7226da4ada53600c782858618ccdb17114aaa2`.
See `native.log`, the retained sample and exact fixture receipts.

The witness uses exact changed catalogue methods, exact ordering of runtime
registry and resume excerpts, the exact default DenyAllPolicy and production
policy/storage slot adapters, exact workflow constructor, real SDK request
validation, and real binding types. The connection, catalog registration
boundary and session-open are inert fixture surfaces. No live worker, real
HTTP/database/session directory, or full Core build. No command execution.
The native ledger covers no/missing/valid/refused/overridden storage
selection, policy and workflow refusals, injected adapter identity, selected
workspaces and timeouts, valid typed storage results, constructor short
circuit, existing test-only policy identity, and completed versus failed
resume. Deliberate fail-closed witness mutations exercise the two altered
routes without changing the product patch. Both controls were caught.

No remote writes.
