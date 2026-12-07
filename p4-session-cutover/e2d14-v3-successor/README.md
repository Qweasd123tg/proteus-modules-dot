# P4 / E2d14: Exercise an ordinary successor of a settled V3 record

E2d13 tested the first transition from V2 to V3. This fixture also
continues from an already settled V3 using the same RecordStore Finish
and guarded promotion. It retains the original first anchor, with no
new format, public endpoint or production code.

Each synthetic donor (JSONL and SQLite) commits three distinct turns.
After each retained successor, fresh observers independently reconstruct
the selected session from disk without a caller-supplied receipt. The
assertions check the exact ordered messages, session UUID and revision.

This is a private storage fixture, not routing the ordinary app through
V3. It does not attest a fresh OS process, interruption recovery or
long-history paging. No original repository or main branch is modified
by this packet.

Apply 0001 after the E2d13 test fixture tree
`63c961c78b1455b7d58a56d32b829969ff920c53`. The resulting test
tree is `15b485b2125b05dd60542cbf2d7b8df6c42d04d8`.
Forward and reverse apply checks passed, and five focused native
tests passed: the two extended donor cases and three prior regressions.
The Modules production tree is unchanged.

Before enabling ordinary writes, the application still needs one
authorized writer to confirm both the stored turn and the stock
ownership record. The bounded reader also has cumulative limits;
one valid-sized turn alone is not a guarantee that the resulting
history fits. This packet does not change those limits.
