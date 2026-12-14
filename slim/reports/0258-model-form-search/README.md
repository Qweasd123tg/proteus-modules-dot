# 0258: One field plan for the model form and settings search

Base Desktop `1a049e3a8f449ab8ec85f99806b25c1127e18e33`. [Patch](../../ready/0258-desktop-share-model-form-search-fields.patch). Production +79/−81 (−2).

Render and index the same provider/profile/locked selector and the same basic/advanced model fields. Keep display-only warnings, order, aliases, grouping and the existing editability checks. `ModelText::ALL` remains for the separate editor preparation loop.

Eight exact hunks across two source files. Focused Rust A/B with actual form functions and search Finder but synthetic graphics: 15,360 cards from 3,072 configurations, 9,984 queries with 13,044 final hits and 156 role-limit cases. Compared warnings, selectors, row visibility, order/rank, targets and expansions. No GPUI window or user profiles.
