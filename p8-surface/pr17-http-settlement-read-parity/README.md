# PR-17: authorized HTTP /send agrees with live and cold history

The existing test now starts a turn through the normal authenticated /send
route, not an in-process direct call. It checks the reply ID and typed output,
one canonical opening and same-turn successful settlement with matching output,
and the existing authenticated live/cold history read without journal writes.
The ACP v1 counterpart already checks its ordinary stdio route separately; it
does not expose this HTTP history route. No transport code or API changed.

Native headless Core targeted test passed, with local fixtures. The recorded
composed build includes earlier display-close, settled ACP, and result-
preservation changes plus a separately compiled test-only owner witness.
Only the named HTTP test result is claimed here. Existing test filter:
`cargo test -p proteus-core --lib app_server::http::tests::session_reads::live_history_matches_cold_journal_after_turn_settlement -- --exact`.
