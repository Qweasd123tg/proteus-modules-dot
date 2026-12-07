# P4 / E2d19: Read the confirmed history through the matched worker

This adds one explicitly selected internal read family. The trusted Core
caller still verifies the loaded profile, installed component descriptor and
ordinary export before selecting a callback-free worker with a single private
method. The locator only names the saved basename and full UUID. It is not a
write grant, on-disk receipt, or fallback request.

The worker rejects pending and non-V3 ownership before reading the receiving
history. It checks the exact selected stable receiver prefix and returns the
confirmed terminal, prefix seal and reconstructed state. The private response
has a distinct selection domain and must fit both typed and JSON-value 4 MiB
checks. This limit does not establish a bound on the IPC envelope or general
paging. Old private readers remain strict and unchanged.

No ordinary Profile/HTTP/CLI routing or installed writer is changed. This is
only a bounded confirmed read, not an end-to-end chat, model or Desktop run.

## Exact trees

* Core production after 0001–0002: `b54c5dba8bfd5b27a1844b3a1fc2cd02d4bb7b93`
  from `9548ec6f71706496000813537e0c9551705b52de`; optional 0005 gives
  `16e2b8ddcafb0193dd301d07293bb034b2007b7c`.
* Modules production after 0003: `7b7d61590eaec88917da0a789580a2dd8cbef819`
  from `8eb4fdb67df8c5b04ba8842dad451f0ee4a9f086`; apply 0004 on top of the
  existing E2d18 fixture plus 0003 for `b3a1d7fbdf27c173a97089c9d1b9f59e8ff811a6`.

A non-test Modules worker and the exact Core/Modules fixtures compiled. On
each disposable JSONL and SQLite donor, two direct real worker processes and
one native Core host invocation through the actual matched worker returned
the entire expected response. The oracle used independently authored
messages, the acknowledged terminal, and the stable on-disk confirmation.
The receiving process was passed neither the oracle nor a write token.
The exact response included eight messages and the same confirmed revision.
The observed durable artifacts did not change; lock diagnostics may update.
This runs the selected Core method under a fixture-attached trusted descriptor,
not ordinary launch, and does not execute all contract or runtime tests.

The eight preceding storage fixture regressions also passed. The separate
Contracts/Protocol unit command did not complete: unchanged baseline
`schema_cache_tests.rs` fails to compile because `Mutex` is not in scope.
The new unit tests are therefore not claimed as passed. The matched
native tests above did execute successfully.
