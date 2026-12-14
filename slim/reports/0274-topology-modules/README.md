# 0274: Build topology rows without a second represented-slots set

Base Core `67be9d73c1344135ec857bf2859345179a103679`. [Patch](../../ready/0274-core-unify-topology-active-module-projection.patch). Product −13, test +4. Compute active hook rows as they are built. Search the sorted catalogue rows for the exact selected (slot, id) pair and insert only missing choices as Unknown. Preserve stable duplicate order and the original plan, catalogue authority, public topology schema and lookup behavior.

Five exact hunks. Focused Rust: 12/12 per side; 555 complete TopologySnapshot serializations matched (including 273 owned snapshots). Included 50,000 synthetic exports and missing choices. This is a diagnostic view, not runtime invocation or a full Core/performance certification.
