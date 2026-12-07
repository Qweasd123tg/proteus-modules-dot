# P4 / E1: Core's private exact saved-session decision

The guarded Core entry checks the exact saved target before any stock
Open or latest-session selection. It can call a matched worker only when
the host independently supplied the trusted, complete stock component
descriptor. It retains the admitted process specification and restricted
internal mode; no public input, configuration flag, or external environment
value makes a worker trusted. The default HTTP startup remains ordinary.

The observer is fallible. LegacyExact identifies the exact ordinary
candidate, not an already acquired writer. CommittedGenesis becomes
MustRouteNew, never the stock/latest path. Actual receiver open and
lease-identity revalidation are separate, and a known UUID cannot be
silently dropped. This patch does not perform a normal CLI or Desktop
launch of a migrated chat.

Apply the [Core patch](patches/01-core-private-exact-owner-startup.patch)
after E0b Core `96edeb52746b35ffe0e0b16b5a88d514082db2cf` with the existing
coordinated lock. Build the Core libtest with `private-conversation`; use
the [controller](checks/check-e1.py) with the reviewed, exact E0b matched
worker and synthetic fixture pins. The independent effective pin in the
fixture is synthetic, not a claim that the normal application's loaded
profile or receiver has been exercised.

## Native result

The actual pinned Core libtest made the private call to the independently
pinned Modules worker. It passed ten decision or refusal checks for each
of JSONL and SQLite, with the donor and Control bytes unchanged. Three
additional native tests covered exact saved-path conversion. The test uses
a real loaded stock component catalog and a separate synthetic profile
pin. It does not exercise the outer ordinary HTTP launcher, construct a
new receiver, or send a turn. See the [native receipt](checks/native-check.json).
