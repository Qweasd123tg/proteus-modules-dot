# Draft V3 exact artifact identifiers

Product path: `src/ui/chat/attachments.rs`. Remote base `032b25c6a1210e45c83b0fa44da62b2840ca273e`; accepted composed base `640c101dd84a7333fa5d7c69e92f236d7501d243`.

| Candidate | Path | SHA256 |
|---|---|---|
| Current cumulative | candidate.patch | 0af35c6a6a0a31bc93971835ffad331e8ded26aa8c800731fea161f548450225 |
| Upstream clean | candidate-clean.patch | 8a3e6516431b1c130ce2ce03e791aa282da02b1d99176a05986a86d00ee96c6b |

Stable Git patch-id both: `3f02e6b8ce2711d97ac00ab3ada95b4fe151f733`.

- Cumulative blob `4c41a788fbd43df678d18dcee021d9d9362f1157` → `4d7b924aeedaad98b50aa062d9e28b0f9bcbe509`.
- Clean blob `75b9a5fa14a6fe883dd2237a984964f87c0ef854` → `b6a9fde7f708a211add8bbba3807e6c39b9a8b95`.
- Both exact isolated forward and reverse checks passed; current composed workspace blob remained preimage. Preserve separate clean/cumulative files.
- Pinned Desktop decoder blob `eb710154ff26d2d8155e5408be1bf5e2e032580d`, row-resize blob `c275d1fd61d7ecad56ac37ba978817d4c7984bb9`.

| Relative artifact | SHA256 |
|---|---|
| fixture.rs | 8f5c5b61887ab03a58c9a53d22ecd9bc82becdd4631f0df6fee49b24ed783539 |
| build.sh | c691913284082ef4d81f94d307502f4721500bd17cacaec5bf9833b17d3c176f |
| extract.py | 66cbc2bfde3e46c176f9848ab4dcd15c4c68b7804e7dfd78c635c7eb92c7b9f0 |
| owner-wrapper.txt | b9076cb14b40fedb630669500999c27f229a43c416ca0793eaf6c90fc832d73a |
| ui/admission.rs | 8f31cbf83ccdefc22bb80105c3cf8be5ff2faca363c39f42f23f10d0b1ac6b56 |
| ui/mod.rs | 490c42966b2c0be248393485035c257d9f339afae70d61c9f634b5cc4f6ae5fd |
| ui/owner_old.rs | c8345c906dbe65cf46c3af65a6596efb9cc4db2a832a98e32ceb433e1d44126b |
| ui/owner_new.rs | ce8ed00b03c4a8ffbdb5fed3fedc900d8b2fd94957590428ce9ce86d3a0469ea |
| ui/render_image/mod.rs | d2490d1a395969a5e7fb1a90dc1fbc28895ae651d829b4f9e6cce544cf5db844 |
| ui/render_image/decode.rs | 54297e8f8519f3a9738e72214d4b68c7d6e985bd55d3fac55f1845e2b396d273 |
| ui/render_image/decode/row_resize.rs | e3a1921f7ab847f2d855416daaace55db94909371ab544a2fb4d2ba9e9be1382 |
| run-benchmark.sh | 250dcef81365d216c9f8446d408d922a4b5984f7a046e402735c2fea4581ee5f |
| report.py | 19b05cbe37c11fafce698a0cecd2641934e356507f539c5b8557b0ddb555e3f1 |
| SOURCE.sha256 | 0fbf520dc156d78da81b7759a7d2ff3fbc70fe6844f65cff573bc7fdd927a513 |
| ELF.sha256 | a451d41e6b01da280dc6514d6faa262a5ecfcccf19a635c797957b20fb3eff1e |
| fixture-system | db7494fd20d2c96608e6cbb6e295e3e1a819e90cfac6e812be90c22892463ebf |
| fixture-counting | e97ab217b6d7c3c1ed11e8c091b71c4033c09d803d7df007fe330d816e9c379a |
| system-build.log | a597f4fa233d804f899e0a7fac8611b3c9be4e661ebfa87b052ce10047a11dc3 |
| counting-build.log | 6c0cace6e735683206fd6df5bb7f5532e958537afb2c107ad1b59e9b767e7bc5 |
| system-parity.log | 078c54a7f6221bdf845f5e005c8a315ec45ed6e25ec74b6150d81ca9ab482821 |
| counting-parity.log | 078c54a7f6221bdf845f5e005c8a315ec45ed6e25ec74b6150d81ca9ab482821 |
| counting.csv | e515a92b770c46bf8d39a3d1e63ff9085d29f095d8929cb36b8c63cd826d7c8b |
| system.csv | 469924291b1ce95e5973af60eeef4205eb163cb0a81c6cf63f5737b52276cc41 |
| system-repeat.csv | 696ac38890e6fb8867c9e800d994a4718ec58fc0b1cee6310205ddfa746b1626 |
| result-summary.txt | 2f70cc66113f33a3f60e585cbb578b16bbd54c308e3a8574fbdc0df94cc14b29 |
| PHASE-REPORT.md | 7f207fe94dd73934583276b21b5c55ce6a0b83a277a6b13ebb0979baa78efe5e |
| REPEAT-REPORT.md | 846f89f1f06fbaf01186e3131a69da2cd63ab76d8bad3b4d6d5288a5208ac599 |
| OUTPUT.sha256 | 53cff3410f490fabffa627c6df51afe76a801fbe5be151d7068689d6e8121b8f |
| benchmark-run.log | 5d39fec9aaf1851627fb6fc44c7b9b456ac6f68c84a44b47ddddf07f166175eb |

The raw fresh-memory process logs (27 independent old/new runs) are each separately identified:
 
| Relative log | SHA256 |
|---|---|
| memory-0-A1.log | a70871d1f3502fdc3936e6f94c20ebded79595e820a6e08dc2431b04be7e54a4 |
| memory-0-A2.log | 991bf693e7fd08a00675fb2190645d96619a8ed10900c6080143375102cc23a9 |
| memory-0-B.log | 5af108272c200ff1525ec38f524cc0964cebe2763877e7e8a8f941f1200809cb |
| memory-1-A1.log | 6066e0f04c04a57966bfe3313758f5b3b0bae169e9793d4c865dcb8a63aa32a7 |
| memory-1-A2.log | e30b375eb4ac895860ac5ebd30eca093a93d63ca16fb117accdc7bc0ac5fbc90 |
| memory-1-B.log | 94315f7b851546dd5bf8af928259035b3685517390e0936058bcba9019db3ec5 |
| memory-2-A1.log | 78bef6edf98823a8e77eed80dc28204791b235723a2252512727007ec81798c1 |
| memory-2-A2.log | 991bf693e7fd08a00675fb2190645d96619a8ed10900c6080143375102cc23a9 |
| memory-2-B.log | 3c842906eb91d59539afa01223f5e64d5ddf8b9e3c93fab52b5ef1f78dddc01e |
| memory-3-A1.log | 852048b7e58979d3bc566a247b3df39fa4dd3b89da63c50e7ea2df24dea31178 |
| memory-3-A2.log | 5c106f5d92615e095ac3ff6ab9365ec4acc3c45a8f4e4ce7d2ea4cf2211b3c90 |
| memory-3-B.log | 24388ba4dab9b2e026501d898c63ace93bda370cf0fbf7c5f3b1d2ae1b7216f5 |
| memory-4-A1.log | 991bf693e7fd08a00675fb2190645d96619a8ed10900c6080143375102cc23a9 |
| memory-4-A2.log | 11cf024b75045e76ce26f5e7878d5ddd380f0456bd080dd5ce34eb84300d9f77 |
| memory-4-B.log | 8c1e4537102747f47d1c71279d9f7d793d3f19e3a894450d4b2541fa7bed5707 |
| memory-5-A1.log | a54664aa548ec07aa4d81b4f0bd59b5baa0f43148146b7d2b2dcf8da30126fd2 |
| memory-5-A2.log | acea8df02b2f1116de5b4d994013808ced9aa336064fc9ab8cdcd80ca9c6d855 |
| memory-5-B.log | 24388ba4dab9b2e026501d898c63ace93bda370cf0fbf7c5f3b1d2ae1b7216f5 |
| memory-6-A1.log | 5c106f5d92615e095ac3ff6ab9365ec4acc3c45a8f4e4ce7d2ea4cf2211b3c90 |
| memory-6-A2.log | a70871d1f3502fdc3936e6f94c20ebded79595e820a6e08dc2431b04be7e54a4 |
| memory-6-B.log | 917f8d6827e12fd4cfe245df6791fccd6a5c8023364215fc03a82f5c833e4d48 |
| memory-7-A1.log | acea8df02b2f1116de5b4d994013808ced9aa336064fc9ab8cdcd80ca9c6d855 |
| memory-7-A2.log | e30b375eb4ac895860ac5ebd30eca093a93d63ca16fb117accdc7bc0ac5fbc90 |
| memory-7-B.log | 321336509e033283a081cebc9a89651144ea6164455eab8970c62264ed30a56a |
| memory-8-A1.log | 852048b7e58979d3bc566a247b3df39fa4dd3b89da63c50e7ea2df24dea31178 |
| memory-8-A2.log | a70871d1f3502fdc3936e6f94c20ebded79595e820a6e08dc2431b04be7e54a4 |
| memory-8-B.log | 24388ba4dab9b2e026501d898c63ace93bda370cf0fbf7c5f3b1d2ae1b7216f5 |

Exact build input/dependency and ELF manifest hashes above; manifests themselves stay with the isolated reproducibility bundle, not internal path text in the draft. Native evidence pending.
