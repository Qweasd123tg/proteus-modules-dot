# TUI Rail visible detail projection V1 — measured HOLD
Exact product base Proteus-harness/Proteus-tui proteus branch 27ce6da4fce8441bf6b4a56fea8926b9773da2f7, path packages/cli-rs/crates/tui/src/tabs/rail.rs, original blob e262a4b71ffe46905c750f7c542557b8f23ff6e0. Product patch 9,697 B SHA-256 86c004901716be4b7f515186eaedd0d04a53534791ed9855f8d06743bdd1cad5. Actual source-derived fixture only, after resolved metadata/name lookup; exact detail formatting and title/selection/order/status-tag witness, not actual State, VCS lookup, native painter/cell parity, or whole-app memory/CPU.

Actual System ELF SHA 19b9753b4ae844a15c3e81a202ad9a197218af12a7d4fed97717a525bfdb9aba and Counting d26e4f1151cacfab16670105b4dc5132f58a874694d8e3b0100ad02095dd4d41. Proof 17 rows, 952 B SHA aa6bd7dc522702bd43e72777875adcbc31501b5b54f1fb2bbcd9caa163e06d13, identical for both. Timing raw 459 records plus COMPLETE, 159,339 B SHA 87b586286afd22ee0fb73146b613fbb5c951b519e0f7948b11ec43414079377e. Counting raw 136 plus COMPLETE, 48,227 B SHA 638c5d8a34213fcecd48e7dcb8dcab62e519e2592c2053d065f5fcb5365634f9. Both rc0, stderr empty, CPU5, own child cwd empty. Independently checked all 595 exact case metadata, order/position/trial and A0/A1/B roles, exact u64 witness/result, tabs × reps rows, positive CPU and wall <= host bracket, allocation held/peak/drop and request invariants; final receipts exact. Counting values identical across repeats within each arm. Old arm baseline is 1 byte larger in these records, consistent with differing CLI arm spelling; use peak/held *above prepared baseline*, not absolute baseline.

CPU/wall absolute figures below are per projection, pooled A0/A1 median vs B median. Paired % is median of nine B-vs-mean(A0,A1) relative changes, not ratio of pooled medians. Above/below columns count B relative to both old controls per triplet. Extra peak is allocator-requested live heap above prepared baseline, not RSS/PSS.

| Case | CPU ns old→new | paired CPU | wall ns old→new | paired wall | CPU B above/below both | extra peak bytes | requests |
|---|---:|---:|---:|---:|---:|---:|---:|
| one_full | 40.18→53.42 | +31.60% | 39.15→52.18 | +32.74% | 9/0 | 100→100 | 2→2 |
| two_full | 85.52→104.94 | +23.73% | 84.53→105.75 | +25.74% | 9/0 | 254→254 | 5→5 |
| four_full | 308.56→320.03 | +2.83% | 308.27→319.10 | +2.23% | 5/0 | 570→570 | 13→13 |
| one_compact | 39.76→47.49 | +20.66% | 38.81→43.47 | +13.63% | 7/1 | 100→100 | 2→2 |
| four_compact | 309.81→114.85 | −62.87% | 309.10→113.81 | −63.29% | 0/9 | 570→384 | 13→5 |
| missing_full | 87.10→120.10 | +34.97% | 86.10→119.20 | +34.53% | 8/0 | 368→368 | 5→5 |
| title_only | 315.96→119.34 | −62.62% | 314.81→118.21 | −63.06% | 0/9 | 570→384 | 13→5 |
| detail_only | 311.00→123.45 | −59.81% | 311.47→122.36 | −59.95% | 0/9 | 570→384 | 13→5 |
| zero_width | 308.33→116.01 | −62.04% | 307.64→114.97 | −62.84% | 0/9 | 570→384 | 13→5 |
| zero_height | 305.71→116.79 | −61.55% | 304.13→115.81 | −61.96% | 0/9 | 570→384 | 13→5 |
| wide_top | 11392.21→4776.63 | −58.66% | 11339.23→4739.02 | −58.29% | 0/9 | 13735→10093 | 318→129 |
| wide_scroll | 11374.55→4638.13 | −59.25% | 11371.89→4606.38 | −59.61% | 0/9 | 13735→10125 | 318→131 |
| wide_compact | 11240.40→3651.30 | −67.63% | 11209.62→3611.94 | −67.56% | 0/9 | 13735→9562 | 318→101 |
| wide_all_visible | 11484.69→11581.26 | −1.07% | 11441.88→11554.54 | −0.86% | 3/3 | 13735→13735 | 318→318 |
| wide_reveal | 11684.30→5501.63 | −52.69% | 11727.16→5467.16 | −52.95% | 0/9 | 13735→10192 | 318→132 |
| wide_new_tab | 11468.83→5175.63 | −55.77% | 11451.01→5138.83 | −55.89% | 0/9 | 13735→10128 | 318→129 |
| wide_drag | 10246.47→4758.30 | −54.09% | 10219.54→4723.07 | −54.02% | 0/9 | 13707→10100 | 318→129 |

Frozen ordinary gate fails independently: one_full and two_full candidate slower than both A in all nine pairs (all nine >5% against paired mean), without allocator gain. Their A/A median spread 6.17% and 2.06% respectively; one_compact and missing_full also adverse (paired +20.66% and +34.97% CPU). Wide all-visible control does not independently show repeatable material adverse (three above/three below both; A/A median 3.83%). Strong large partial/compact projection gains do not compensate frozen ordinary controls. No acceptance, no native/build count, no further rerun/retuning/publish. Actual complete State and UI graph admission remains HOLD (exact dependencies missing).