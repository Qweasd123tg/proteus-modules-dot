# 0252: Commit the Desktop model binding once

Base Desktop `1a049e3a8f449ab8ec85f99806b25c1127e18e33`. [Patch](../../ready/0252-desktop-bind-picked-model-once.patch). Production +77/−81 (−4).

Share the lookup order: saved alias, current root binding, then definitions in catalog order. Choose a model in a single local draft update, without temporarily clearing the binding first. An explicit private preset edit still differs from picking: the former may update an unshared preset in place. Preserve root versus role checks, preset identity including effort/budget, no-op behavior and the separate read-only alias path.

Exact source round-trip: five hunks; `22ae5524` → `3bc80707`. Focused Rust test of the real methods with projected Draft/editor state: seven existing tests per side and a differential matrix with 18,000 ID choices, 50,400 operations, follow-up actions and 16,200 comparisons of page loading states. Denied edits and no-ops were included. No GPUI, actual HTTP or saving a profile on disk.
