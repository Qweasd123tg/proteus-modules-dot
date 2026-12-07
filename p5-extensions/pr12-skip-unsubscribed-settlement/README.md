# P5 / PR12 — do not construct unobserved TurnSettled payloads

On exact Core source tree `91cfc67c8df4f1a4de497ee5334f334363d4ac31`,
an ordinary turn cloned its output, arbitrary JSON metadata, error string and
working directory before dispatch learned there were no subscribers to
`TurnSettled`. The new private producer guard mirrors the earlier TurnStarted
fast path. It takes the same bound, immutable route selection, and only skips
when there are no subscribers and the attribution matches the execution
scope. A mismatched attribution still goes through the existing dispatch
validation and warning path. Active handler order, timeout, authorization,
scope checks and durable terminal outcome are unchanged.

The patch applies after the
[three-patch Core replay](https://github.com/Qweasd123tg/proteus-modules-dot/tree/346dfb89794887e1b183bdf6a597c2a8dbd96931/verification/core-source-replay-2026-12-07-lifecycle).
It yields tree `180f195eaf64ebf603a74774411f311f6e2fa391`; reverse application
returns the exact input tree. Patch SHA-256
`bc26d560749b2dfade0905ccd6a37f0de007872269666ed55de8d61a49e02d56`.

Native Core suite counts and compile target are in `native.json`. These are
functional regressions (routing, scope checks, settlement, history); no
dedicated allocation benchmark, GUI, provider or Portable run.
