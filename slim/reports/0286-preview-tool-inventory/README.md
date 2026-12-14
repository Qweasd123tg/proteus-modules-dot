# 0286-preview-tool-inventory

[Patch](../../ready/0286-core-remove-duplicated-tool-preview-inventory.patch).

Base Core `67be9d73c1344135ec857bf2859345179a103679`. Product and targeted test diff +70/−99 (−29). Keep the process discovery list as the owner of its descriptions. The configuration preview merges it by name with registered tools on demand instead of cloning missing entries into a second retained registry list. Refreshed rows can warn but don't enable newly discovered tools. Executable ToolRegistry, admission, and policy are unchanged.

Eleven exact hunks. 5,061 fixture JSON outputs matched byte for byte, including duplicate IDs/owners, inactive rows, fallback and conflict warnings; two existing test bodies passed before and after. In a synthetic 2,000 duplicate case the isolated view cost rose 1.397→1.747 ms, while an earlier ~6.9 ms duplicate preparation step disappeared. These are phase-local fixture timings, not AppServer latency or whole-app RAM. Standalone patch; 12 permitted source orders with #0232/#0253/#0259 round-trip exactly.
