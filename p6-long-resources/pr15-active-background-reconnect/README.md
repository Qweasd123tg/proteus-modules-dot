# P6: active peer across client disconnect and a later parent turn

A local native Core running the ordinary HTTP server and genuine JSONL storage worker created two chats with distinct UUIDs. A sealed synthetic Workflow in each used the existing spawn_agent operation to start a separate real child process. Both child processes ran the same fixed fake Workflow; both had the same logical path and generation. Neither models nor arbitrary tools were called. The parent /send requests returned completed turn output before disconnect; the parent workflows did not hold their turns open.

| Point observed | Session A | Session B |
|---|---|---|
| Parent turn finished | running, generation 1 | running, generation 1 |
| Client disconnected, then new HTTP client resumed A and an independent SSE snapshot confirmed the UUID | later turn reports running, first poll empty | running |
| Ordinary interrupt_agent addressed to A | child handled cancel; wait_agent delivered one cancelled completion | still running, poll empty |
| Fixture released B | repeated interrupt already_terminal, two later A polls empty | one completed result, then empty |

The terminal count is observed via wait_agent; querying list_agents can continue to report terminal state, which is not a second completion. The ordinary HTTP server was the same process throughout. Does not establish a durable background scheduler, survival of process/server restart, native Desktop/UI or SSE terminal-event uniqueness. No production, config defaults, permissions or protocol changes.

## Reproduce

Python 3.11+, on a Linux machine with the exact prerequisite artifacts. verify.py checks sha256 of the native Core CLI (tree df224f14a01ac24aaa480e3d6ebd897963753366), storage module, fake reference module and two existing test helpers. No builds, external network or credentials are needed. A transient random token is used only on a loopback-bound temporary HTTP server. All synthetic sessions live below a temporary root.

    python -B verify.py --core-source /path/to/core-checkout \
        --cli /path/to/exact/proteus --worker /path/to/proteus-session-storage-module-p5 \
        --reference /path/to/proteus-reference-module --output check.json

The closed fixture and driver reuse the setup patterns of the earlier completed-but-unread reconnect and active-parent cancel controls, but the child specifically remains running after the parent turn has finished; a different authenticated client reconnects before cancellation. All assertions in the final verifier passed with a clean native shutdown.
