# 0285: Render Skills without the intermediate catalog and provider set

Base Desktop `1a049e3a8f449ab8ec85f99806b25c1127e18e33`. [Patch](../../ready/0285-desktop-render-skill-rows-without-staging-catalog.patch). Product +20/−19. Count and check whether a second provider exists using the existing ordered iterator, then render directly in the final row vector. Reuse each draft toggle decision for the header count and distinguish saved state from package availability. Duplicate rows, labels, warnings and action scope are unchanged.

Four exact hunks. Focused static Rust 1.100.1 before/after: 57,792 page variants, 123,480 rows/actions and 37,044 package warnings matched. Counted half as many draft lookups in the fixture, no production timings or resident RAM claim. The methods ran with synthetic DTOs and graphical markers, not a live Desktop.
