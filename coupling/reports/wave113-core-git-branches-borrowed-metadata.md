# W113 — encode normal branch metadata from borrowed Git output

Exact Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`, base tree
`0de6d898279f6699b67db599c2fe49f5099446b2`; duplicate review used
Dot `35377cc88dc143c540e59e801b3b6201a8ed0317`. The log endpoint already
has a related projection; the branch endpoint did not.

`GET /workspace/branches` used to own a new string for the name, author
and summary of every branch, plus each nonempty upstream and the
symbolic HEAD. It now borrows those fields directly for JSON encoding
on the same blocking worker; the route receives final bytes, as it
already does for the Git log. No Git arguments changed. The order,
wire key order, optional values, errors, incomplete-output treatment,
lossy UTF-8 and entry limits are unchanged. The captured stdout retains
only compact capacity during encoding; no private session or repository
data was used for the checks.

## Counting harness and tradeoff

`extract.py` extracts the actual old/new branch implementation into
`old.rs` and `new.rs`. `measure.rs` replaces only the Git I/O with
synthetic stdout and uses the same serde JSON/bytes crates. The counter
starts with stdout captured; it verifies identical JSON per run.
Extra peak counts live Rust allocator bytes above the captured fixture
and reference bytes, not PSS or actual process memory. The raw source
remains live during new serialization; before, strings copied out of it
remained live instead.

| Branches | Alloc/realloc | Requested bytes | Additional live peak bytes |
|---:|---:|---:|---:|
| 1 | 10 → 7 | 1,017 → 883 | 638 → 553 |
| 50 | 200 → 17 | 51,601 → 48,362 | 22,112 → 20,842 |
| 1,000 | 3,691 → 25 | 852,840 → 802,411 | 269,687 → 251,947 |

The 1,000-branch fixture has 114,658 raw bytes and produces a 196,392-byte
JSON reply. The serializer and its output still dominate requested bytes.
This extraction excludes Git, Tokio, HTTP transfer, startup and desktop.

## Exact trees

Standalone patch SHA-256
`76f22addba2ac5d88e31a57e18dc416254f3436c3ed434fcfd13d623982debe4`,
tree `fa8600d47640fdebf9e0910c3ea75a56d50a4d6a`. Fresh-index apply and reverse
verified. Dot #0346 touches the same route: use the alternate
`stacked-after-0346.patch` **instead of** the standalone patch when #0346
is already present. Both paths preserve their respective root/address
resolution. Alternate SHA-256
`8c358ce1a2f6f067042bcab6d395d9b0469fad17d7f0fba4356d160d57b1b8bd`;
exact #0346 tree `e6ef57885553161ba6b65006d84bb348d1cfedfb` → combined
`137607a7e122c877e3bb4885c7d3742e320663ef` and exact reverse verified.

## Native verification

Build command for both trees: `cargo +1.95.0 test --frozen -j2 -p proteus-core
--lib --no-run --message-format=json`, then exact native filters with
prebuilt inert test modules. Standalone ELF SHA-256:
`87f9ee75abcc8ce940e22e7d677fc5f551260a8f80f1f91a2830662cc46f25da`.

Standalone 11/11: two bounded conversion/escaping tests, eight Git
history/workspace tests, and one local Git fixture with upstream metadata.
The branch route was driven through its actual HTTP handler (no open
listener), once with no repository and once with a disposable Git root.
The fixtures create test refs/commits only in temporary directories.
No actual repository was changed; no network, runtime model, or Desktop
process was used. Logs `FINAL.tests.log`, `FINAL.git-history.log`,
`FINAL.branch-write-fixture.log`.

Combined with #0346: 11/11 (the same two conversion and eight Git
history/workspace checks, plus #0346's admitted-read ownership regression).
Both libtest compilations verified `fresh=false` and this checkout's
manifest path; combined ELF SHA-256
`910ea9257abd5c863216d2ea00c4a945ffbdf60691908d1830cafbbcf5b4fe31`.
Logs: `STACK.tests.log`, `STACK.git-history.log`, `STACK.root-fixture.log`.

[A/B сравнение](../diagnostics/wave113-core-git-branches/measure.rs) · [Вариант после #0346](../diagnostics/wave113-core-git-branches/stacked-after-0346.patch).
