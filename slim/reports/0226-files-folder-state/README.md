# 0226 — One state per Files folder

Extensions `90fc23065090f5ea37b470ed5c297fdafce16cf5`; SHA-256 `2f74d8f0a1e74ab3e97fbecbbf17783f01cef2f5fc482555a6e0b0eb8bf8d917`. Three collections are replaced by mutually exclusive folder states: fresh, stale, failed, or parked. A pending listing can show the prior rows as before, a failure does not become an empty folder, and a parked folder can release the rows without losing the state needed to reopen. Open and selected paths remain separate. Product −7 lines; tests net unchanged.

Tested independently or in either order with #0214/#0216/#0219, including reverse to exact source blobs. Four native SDK/Files variants passed 52 selected stock tests and one extra probe each. That probe compared 65 cases, 379 tree snapshots and 1,360 in-frame reads, exactly 190,572 bytes identical. This includes failed reads and retries, partial listings, and the 64-folder background budget. No real HTTP or Desktop UI, or memory performance claim.
