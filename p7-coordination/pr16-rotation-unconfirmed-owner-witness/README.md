# P7: refuse stdio rotation before previous owner settlement

A real, held launch reservation prevents the current owner from settling.
The existing native stdio wire fixture first makes a NewSession request. It
must receive one correlated error without the next session's startup event.
The original Shutdown request follows and still produces one checked
failure and output EOF without a false successful shutdown event.

This extends the existing test, not production code or the wire protocol.
The test holds the real existing reservation, with a zero test deadline,
on a native Core with the production parser and serializer on bounded
duplex I/O. Both related controls (HTTP retains the owner and successful
real local peer cancel-before-Shutdown) also passed on the exact receipt
tree. No separate installed CLI, GUI, Portable or unbounded process kill
claims. Apply after the published stdio checked-timeout witness.
