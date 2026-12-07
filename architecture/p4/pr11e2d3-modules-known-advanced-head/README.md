# P4 / E2d3: Resolve one independently pinned advanced head in Modules

This slice moves the first known append from a test-only projection into
the private Modules domain. A checked stock owner request and independently
retained full terminal receipt jointly authorize **one read**. The existing
profile, stock identity, Control and prepared seals are rechecked. A single
SQLite READ_ONLY snapshot verifies the exact current receiver head,
attempt/terminal identity and absence of a pending attempt, and gives back
the literal recorded terminal. It does not open a receiver writer or select
whatever is latest. From that exact terminal the projection preserves the
old seed and appends exactly the recorded pair; no request replay or
synthesis of usage or context.

The production patch introduces no new ordinary request, public app API,
CLI option, default launcher, or storage-worker wire method. Existing
genesis-only ReadSeed and old owner observation keep their existing
contract. The ignored test is only an independent trusted caller and
result oracle; the domain resolution itself is not test-only. A held
stock fence or SQLite bookkeeping is not a claim of zero filesystem I/O.

Apply 0001 to exact Modules E2c2 production
`365713940913c2981eb91c0eabbfe87da2a86ab9` (result
`d16b77dbec14276a249ef1a7861d91f3e8ed3e40`). For the native harness
apply 0002 after 0001 (result `cad3dfbfd9166a7796f73e62b984b73ac239a76f`).
Use the Unix private-owner-resolution build and exact independently
retained E2d2a fixtures. This slice is not a durable product receipt
lifecycle, trusted Desktop caller, general advanced-history support,
or full P4 acceptance.

Both native runs on the retained actual caller-owned JSONL and SQLite
fixtures returned the same four canonical messages and exact receiver
head 1/history revision 3. This time the Modules domain reads the
original receiving database, not a normalized copy, and no Core or writer
process is launched. The source, receiver DB/WAL, and durable file
identities were unchanged. Existing stock lock PID text updated; the first
read also updated only the existing SQLite SHM, with no SHM change on
repeat. The non-test library built, two pure projection tests and the
existing owner-resolution regression passed. No full suite was run.

To rerun, pass an explicit private E2d2a run directory, independently
retained report and both cutover SHA-256 pins, the new fixture ELF and
pin, the unchanged E0b helper and E2d1 cold controller, and a separate
private diagnostics directory. No install or user profile is modified.
