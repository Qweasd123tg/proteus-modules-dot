# 0272: Remove the Python Workflow example's Peer forwarder

Base Core `67be9d73c1344135ec857bf2859345179a103679`. [Patch](../../ready/0272-example-remove-workflow-peer-forwarder.patch). Example only +7/−18 (−11). Pass the existing InvocationContext to the example functions; no change to the stdio entry point, capability checks, checkpoint order or callback behavior. [Optional README correction](workflow-example-readme.patch) documents v1 and stream RPCs; not counted separately.

Seven exact source hunks and round-trip. Real Python stdio example with a pre-scripted local host: four handshake cases (two expected rejections), 124 executions per side and 2,930 identical frames after normalizing random UUIDs. Includes continuation, replacement/no replacement, preserved tool ID, refusal and cancellation at each of 21 callback points. No real Rust Core integration, live model, or disk restart test.
