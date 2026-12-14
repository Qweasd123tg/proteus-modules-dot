# 0256: One cached root for the Context popup

Base Extensions `2664fbd16f94a5598762f21eda6d19690dc65659`. [Patch](../../ready/0256-extensions-one-context-popup-root.patch). Production +34/−37 (−3). Pending has no cached root, success has a root without a retry deadline, failure has a root with its existing retry deadline. Carry only the error root across a hint change on the same origin; preserve invalidation, refresh, routing and retry policy.

Four hunks on the exact source and reversibility checked. On standalone upstream SDK: 13/13 native tests per side, identical stock stdio output (55 inputs, 93 output frames), plus 196 differential cases with synthetic HTTP responses and controlled time. All 3,132 output frames matched; tested late results, pending, ready, errors, release, Arc identity and 5-second retry. No real HTTP or GPUI. With #0219/#0247/#0249 source application and reversal verified, but that stack's native repeat did not run due to disk budget.
