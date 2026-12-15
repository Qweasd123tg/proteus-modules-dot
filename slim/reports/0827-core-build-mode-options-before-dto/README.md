# ARCH174 Core: finish permission choices before constructing the selector

Build the complete permission choice list once, then pass it into the
existing `select` constructor. Previously the renderer built the settings
DTO, indexed its first row, matched the serialized-facing control variant,
and reopened its options vector to append the legacy display choice. That
index/variant round-trip is gone; both borrowed and owned model-setting views
still use the same renderer. The active legacy Auto value is shown last only
when already selected. All other modes, descriptions, model/effort rows and
catalogue-error ordering are unchanged. One file, +19/-19 including a more
exact assertion for the protected option suffix.

This only changes display construction. Setter/admission logic (including
legacy client requests), policy, approval and sandbox behavior, actual
effective mode, transport shape and ACK are untouched.

## Exact Git evidence

Dot `d2ad52d0ded47fd7febc69d6c4b1bbc91fb9b92e` through #0826, no
#0824/#0631; #0693 uses its after-#0682 variant. Nineteen strict apply,
whitespace and rollback pairs (see `trees.log`). The verifier also checks
the local mutation/admission and host projection bodies, wire DTOs, ACP
rendering and domain mode definitions are byte-identical on each pair.

| Core source | Before tree | After tree |
|---|---|---|
| Current `438d692256c7ba7816752ce707d71127a6ceed73` | `7b87982e7c0ffe4a26130b460ee4e1d23c0de52b` | `12883f16fe8929c51244dcebc5c42931e2d9276f` |
| Current +#0799/#0805/#0811/#0817/#0822 | `b868a5d25bacd91eea2bf2cbf175fbf075c87af8` | `2dab87de7aa3c01ed4ad62faa9503a44dbf26cab` |
| Historical clean `ef797c48ce4b10e39b821d90f50b45593b26ff4d` | `7e4105b1da86c30c3c30a412655f1aa1198f7faf` | `9cd38c6f9497a8c3688a881ddb6d98ab66e2b9c2` |
| Historical full compatible 69-change Core stack through #0826 | `9abb248591551a1ee1839b5fbd79256eea048ffc` | `9bd985f193f8559079a3cbc862a39d609399b34d` |

Root's independent alternate-index checker also ran current and current
plus the pending Core patches. No original repository writes.

## Native display/ACP differential

Rust 1.100.1 with warnings denied. Compiled actual permission enum,
selection renderer (borrowed and owned paths), DTOs and ACP projection
against the real `agent_client_protocol` library. Every mode was exercised
with synthetic available, missing, hidden and duplicate model rows,
Unicode, varied effort lists, and a failed catalogue. Checks include the
exact option descriptions and JSON/ACP bytes, preserving the existing
laziness when the catalogue is unavailable. Native 8,448 scenarios
(4,224 catalogue failures), eight explicit iterator checks and 2/2
unit-harness tests per basis and variant. Both variants passed on all four
bases. A reverse-order repeat completed on current plus pending patches,
then the shared temporary-volume guard stopped the supplemental repeats.
All 11 completed executions produced the
same framed HTTP-settings-DTO + ACP wire digest:

`98188be4ead1551e9aa1b4986fdc1e90bf608252672bca25a484fb88ac5d178a`.

Offering Auto unconditionally or moving it ahead of the ordinary choices
was detected by the independent oracle. The isolated permission Vec
capacity for active Auto went from six to four slots on this toolchain;
the three ordinary modes stayed at three. This is not an app memory/speed
claim. No live HTTP/ACP session, provider, approval or full Core suite.

Reproduce with `python3 -B verify.py` and `./run.sh` with
the stock/about-to-change labels from `sources/` in either order, plus
`negative-unconditional negative-first`. Temporary binaries and Git
indices were placed in /tmp and removed. The supplemental reverse-order
repeat did not restart after the shared disk dropped below its 430 MiB
guard; this does not replace or limit the completed per-basis A/B.
