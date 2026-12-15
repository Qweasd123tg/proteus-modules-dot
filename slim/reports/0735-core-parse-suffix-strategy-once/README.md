# ARCH158 · Core example: one validated compaction strategy

Core `ef797c48ce4b10e39b821d90f50b45593b26ff4d`, Dot `6e06a77a17c4581f6a866962e4674d6a523763eb`. Candidate only, no original checkout or remote changes.

The `python_suffix` example parsed its strategy at initialize, stored it as a proxy dictionary, then made and revalidated two dictionary copies per ordinary BeforeContext event. It also rebuilt the input with substituted messages, checking the same input shape and request again. Store the existing two validated integers as an immutable pair, validate the input envelope once, and pass the independently checked prior candidate messages directly to compaction. Drop the private output wrapper unwrapped immediately by the only caller. One file, **+40/−48 = −8 example lines**. The JSON-RPC envelope and both history validations stay in place.

The compaction boundary, skip causes, retained request-only context, received order, and preservation of a previous hook's change are identical. Validation keeps the original order: event and candidate container, input shape/request and original rows, then candidate rows. The row list's “not an object” precedence is kept, even over an earlier row's invalid parts. The untrusted original list and prior candidate list are not presumed identical. No change to permissions, capabilities, external contracts, session replay, persistence, or the Rust production runtime.

## Native proof

`probe.py` drives the actual example's Component v1 subprocess entry point. An independent suffix oracle checks 3,534 normal BeforeContext cases and wire manifests over 6 successful configurations; 16 initialize refusals, 132 mixed malformed/other-hook cases and 6 unknown-method refusals are checked separately per variant. Limits include the defaults, one retained turn, more requested turns than exist, near-i64-sized options, empty and 251-row lists, mixed conversation/request/trace parts, old context and prior changes. Test fixtures are isolated and offline.

Stock, candidate, #0729-series stock and #0729-series candidate all yield the same SHA-256 of exact request/response bytes plus exit statuses:
`18f7b3583d0d2eb3d11c7125c81db6877d710f1d1c147fbe3fb5a4f1008215e0`.
Removing either list validation caused the proof to fail. The separate existing ARCH157 envelope probe restricted to this component agrees for 76 subprocess starts per variant (6 accepted and 70 refused, 2 regular calls), exact UTF-8 trace 41,993 bytes, SHA-256 `6b84ec2109448c642e0118ab87df0d0b501b4e27c9ae64f6f97cc2df96b24046`.

In a separate 64-call Python profiler run, the same payload and answers yielded:

| Calls | Stock | Candidate |
|---|---:|---:|
| `validate_strategy` (including initialize) | 129 | 1 |
| `require_object(..., "ContextPreparationInput")` | 192 | 64 |
| Lists validated | 128 | 128 |
| `compact` | 64 | 64 |

All four variants return exact profile-run wire hash `28cf3289bf543606368ab9b15cb290803b5c24db461c8301935e275b0fb84562`. Counts identify removed duplicate work, not measured wall time or app RAM savings. No Cargo, HTTP integrated runtime, complete app build, production model or GPUI tests.

Run from exact extracted source trees (see `verify.py`):

```sh
for variant in stock chosen stack-stock stack-chosen; do
    python3 -B probe.py "$variant"
    python3 -B probe.py "$variant" profile
done
```

## Git proof

`trees.log` records 13 exact pairs from isolated cached-index tests, including candidate-before/after stack equality, forward/reverse, whitespace, and all verified executable modes and blobs in `examples/modules/`. The normal proof uses the exact tested source slice in each case. The 53-change Core series includes the #0726 installer patch and #0729 example initialization patch. #0631 is excluded; the #0693 companion intended after #0682 is used; optional H/B/O corrections remain optional.

| Core base | Before tree | With patch tree |
|---|---|---|
| Stock | `7e4105b1da86c30c3c30a412655f1aa1198f7faf` | `e2039da0a860c1d8122d88bcbdb9df854a7af18f` |
| 53 compatible patches through #0729 | `ca23d4fa3ad90ce80b7dfb142a2248d7e031fd64` | `5518491a120b0a1b25a1d27b37cb5424bc4a2c3c` |
| With optional H/B | `2689c883d2c6767095c98d832a9d6737f15c2db1` | `e1114e4d40a50f9db8a0bf5535e440fe340db7c7` |
| With optional H/B/O | `9efa9a6a809f59be5997bdde1d77e5541748e4c9` | `dced3040b1bf95c9335be0bd841a9f7f47f95e6f` |
