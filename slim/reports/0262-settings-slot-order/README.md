# 0262: Share ordered settings slots between navigation and search

Base Desktop `1a049e3a8f449ab8ec85f99806b25c1127e18e33`, **apply after #0258** to match the tested search source. [Patch](../../ready/0262-desktop-share-settings-slot-order.patch). Production +30/−40 (−10).

Generate an ordered set of slot IDs once in the catalogue. Navigation continues to map the list to pages; search no longer constructs pages only to translate them back to IDs. Keep the separate Hooks index, policy/context page positioning, active Storage rules and fallback slot order. Reuse the existing slot-to-page mapping for tools.

Five exact hunks across two blobs, including apply/reverse on the tested stack. Rust 1.100.1: nine existing catalogue/search tests per side and one differential harness; 72 profiles, 2,880 queries, 20,663 ranked and 19,791 final results. Match includes navigation order and targets, disclosures, duplicate slots, protected field visibility and private defaults. Real catalogue/search code with synthetic DTOs, not GPUI or the whole client.
