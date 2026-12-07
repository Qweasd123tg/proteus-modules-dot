# P6 / PR15: verified error and EOF on checked stdio close

The stdio server keeps the same request parser, writer queue, shutdown
logic, output order and post-launch loop. A private I/O split lets a
test use the production byte protocol on bounded in-memory I/O with an
actual AppServer, a real held launch reservation, and a zero test-only
settlement duration.

The test sends an ordinary Shutdown request and keeps caller input open
until the server output closes. There is one correlated error reply,
no Shutdown event and a real output EOF. The still-held owner remains
unconfirmed. Two existing native controls (HTTP retention and real
local peer settlement) also pass on the same source composition.

Apply after the staged Core CLI follow-up. This is native Core with
production serialization, not a separate installed CLI/tcp/Portable
run, and it does not change the negotiation, permissions or deadline.
