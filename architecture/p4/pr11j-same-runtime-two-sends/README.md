# P4 / PR11j: two ordinary sends in one selected text runtime

Apply patches 01 through 04 to the exact Core tree after PR11i. They use the existing PR11e SQLite carrier; no new external protocol or database schema. The opt-in test route can admit at most two turns. Stock startup and the default routes are not switched. This is not P4 completion.

- The SQLite fixture keeps one writer and one lease. Each attempt is tied to the last confirmed predecessor and has its own operation IDs.
- The Core admits the next turn only when both the selected terminal and in-memory view advance from that exact predecessor. An unconfirmed terminal closes the path rather than redispatching.
- The selected mode cannot use the infallible permission setter to change mode silently. The staged direct-setter helper is compiled but not invoked by the TCP matrix; the wire probe independently checks refusal of a per-turn override.
- The negative probe holds the real post-commit acknowledgment, then withholds exact readback. It sends a distinct second request and checks no second Workflow entry or durable terminal.

The test runner uses Loopback TCP on IPv4 and synthetic copied sessions. Input examples are intentionally non-networked workflows using a local model stub; the original archives are mounted read-only. The warm/cold comparison uses a separate immutable read of the new SQLite records, not just data returned by the client endpoint. No cross-restart deduplication, multi-turn SSE behavior, production startup, attachment or Portable parity is inferred here.
