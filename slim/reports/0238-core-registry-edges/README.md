# 0238 — Remove unreachable fake-tool edges in the topology builder

Core `f39b64d1ba4894127571ffea32c156d0037a9b8b`, candidate SHA-256 `ae943a53ae1b0662a9c4f14a6a033d8742fb27d605f457b64bed2bda5fc06433`. The private builder only projects registered tools; missing selections are warnings, not fake nodes. Remove the branch that pretended otherwise. Public renderers still accept snapshots with unregistered tools and preserve both labels. Registered-tool ordering/dedup checks stay, and the external states are tested at their real entry point. Product −11, tests net zero.

Three native runs on each version: 24/24 (22 stock and two matrices), 640 JSON snapshots and six renders each, 9,114,870 exact bytes. Includes real builders with owned/borrowed inputs plus external snapshots. Config supplied by fixture; not full Core or a live plugin catalog.
