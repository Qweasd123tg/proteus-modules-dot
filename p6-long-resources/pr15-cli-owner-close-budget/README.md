# P6 / PR15: give the CLI time to receive a checked owner-close result

The ordinary CLI now gives its own stdio child the same 10-second
collaboration-settle budget used by the server, plus 2 seconds for the
ordinary acknowledgment and drain. There is still one absolute parent
deadline; a child that never answers remains bounded, but the outside
limit before forced cleanup is now 12 seconds, not 2 seconds.
This does not promise arbitrary root-run drain duration, OS reaping,
or Desktop process-group shutdown. No wire/API/rights change.

On the coherent Core patched build in inputs.json, three native CLI
supervisor tests passed using their original injected 2-second test deadlines:
silent child, trailing stdout, and server error before child exit. These
tests do not simulate the actual 10-second server wait over external stdio.
The new actual CLI binary was also used for the separate session-rotation test.
