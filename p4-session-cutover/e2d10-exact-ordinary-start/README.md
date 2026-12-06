# P4 / E2d10: Assert the saved session UUID at ordinary HTTP server startup

The optional CLI flag `--expect-session-id` is accepted only with an
explicit `--resume-session` on `server http`. It requires a nonnil
UUID and the exact absolute saved directory. Core uses the existing
ordinary load and the same storage descriptor it checked before history
preparation. If the path or occupant does not match, startup fails
instead of trying the default/latest chat. This check selects an
existing object; it grants no new permission or migrated writer.

Ordinary startups without the flag keep their existing path-only
behavior. The flag is not an environment preference and is not
recognized by older Core releases. A client asserting a UUID on an
older binary must surface the error, not relaunch without the assertion.

Apply Core 0001–0002 in order to the E2d9 production tree
`a3550534d38aa427eb4852dd6eb00ab21e600968`; it yields
`9548ec6f71706496000813537e0c9551705b52de`.
This does not switch Desktop, the private immutable API, or
ordinary writer ownership after a migrated chat has been opened.

Built and ran the actual non-test Core binary with default features.
On disposable ordinary JSONL and SQLite sessions, the exact and old
explicit launches returned the intended UUID and shut down cleanly.
Both a different UUID and an absent directory failed before readiness
without adding a fallback slot. Five invalid CLI-selector combinations
were separately refused. There were no chat turns, real user sessions,
or Desktop/installed runtime changes tested here.
