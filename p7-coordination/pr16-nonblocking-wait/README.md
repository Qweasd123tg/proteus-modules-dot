# P7 / PR-16: polling does not create a coordination owner

A zero-timeout poll reads only its current completion queue. Before this
change it registered a notifier even for an absent session. Under the
existing table bound this evicted the oldest finished session and its
unread result. No registration is needed to poll once; real waits still
register before reading and keep the same notification and recheck logic.

Apply the diagnostic-only test patch for the negative control, then the
production patch. Both patches apply in that order to the pinned source.
Exact native source trees and executable hashes are in outcomes.json.

```sh
cargo test -p proteus-core --lib core::agent_control::collaboration::tests::wait::empty_nonblocking_wait_preserves_another_sessions_unread_completion -- --exact
cargo test -p proteus-core --lib core::agent_control::collaboration::tests::wait::competing_waiter_keeps_waiting_after_another_consumer_takes_the_update -- --exact
```

The first test failed with a missing completion before the fix; both passed
after. Host admission is still required, and the retained result remains
one-shot. This does not change capacity, eviction on real registrations,
positive timeout, authorization, or restart durability.
