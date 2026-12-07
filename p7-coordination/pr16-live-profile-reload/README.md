# P7 / PR16: publishing a new profile preserves an existing peer

An ordinary AppServer is initialized with a role and starts one local peer
over the existing stdio contract. While that peer is alive, the AppServer
publishes a parsed profile that removes its role. The original process
receives its queued message, completes once with the same identity, and no
replacement process is created by an explicit attempt to resume via the
removed role.

This is a test-only patch. Native targeted Core test passed on the source
composition in inputs.json, along with the Task registry-source check. Uses
real role publication, events and local process/protocol with a synthetic
fixture. Does not exercise file watcher debounce, permission changes, a
process restart, durable continuation, Desktop or Portable.
