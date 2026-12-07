# P4: one exact attempt, owned through HTTP disconnect

Apply the two independent source candidates to Core tree `02938cb5e958a2c07107ac89dc15c84547cf81e7` after the E74 mixed read proof. The intermediate tree is `c87f2ccfbeab1cd31517f497d0ad3ed4ea97ed25`; the combined tree is `cdd357706e902075300aecc88a2a7221b0dcb5fb`. Both directions were checked with Git. The files are intentionally **not registered** in the runtime, not a feature or write authorization.

- The one-shot arm needs an explicit host-selected exact alias and ID, and one accepted attach of that pair. Consumption is atomic; rejection after consumption, duplicate requests, a repeated read or a lost response cannot cause another attempt. Isolated Rust: 4/4.
- The listener-owned task keeps a join handle after losing the HTTP waiter. Shutdown closes admission before awaiting it, another waiter can finish an interrupted join, and panic leaves a persistent shutdown failure. Isolated Rust/Tokio: 3/3. A join only proves the wrapper finished; the supplied operation still must explicitly settle and reap the actual writer before returning.

Neither file changes the HTTP router, portable/desktop startup or default behavior. Still required: real separately admitted writer; exact post-restart durable receipt on JSONL and SQLite; Desktop launch. Do not retry an unknown physical result and do not convert a confirmed read into write authority.
