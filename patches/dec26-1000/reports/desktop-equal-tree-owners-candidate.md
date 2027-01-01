# HOLD — Desktop: не удерживать прежние строки равного дерева после принятия нового кадра

**Кандидат, не номер DOT, не вливать до нативной проверки и приемлемой задержки.** База e4275495dc9f4ed2153f9e7c5ecfb0469cb1031e; AGENTS прочитан. Единственный путь src/ui/extensions/declarative/tree.rs 54a4e302120b373fff8cdace7067f294754594bc → 5b8e57a6cdc302e11b0baccbef3dd1ee19bc80b5. SHA256 6bdf28238e9632e9fc4386abd49270e600f5e858355e39d108e0764a398e7b9b, blob daf272d9886c608c46be616a90155794776d11f3, patch-id b431f9a772e8863faaff570b4e08b8db817d8462. Exact strict apply/reverse verified. Не меняет wire, права, vendor, editor, pins или Forge.

## Реальный источник
Tree::set_rows возвращает early при глубоких равных строках, сохраняя предыдущий Arc<Vec<Row>>. DeclarativeView::install_frame уже принял новый Node::Tree / ViewFrame и fields::prepare вызывает set_rows. Даже при логическом равенстве разные декодированные векторы остаются владеть отдельными строками/path/hint и menu Arc<Value>. В bundled Files panel_body warning/truncation banner independent of rows; panel_root только подавляет неизменившийся poll. Banner-only или неполлинг refresh публикует новый frame при точно равных rows. Exact actual Files panel_body/row_fields/menu extracted, pinned SDK serialization. Реальный wire 800/3200/8192 rows = 1,229,641 / 4,916,041 / 12,583,753 bytes, новая warning +55 bytes, все rows глубоко равны включая menu. 8192 разрешён producer test и frame≤16MiB, stress не обычный проект.
 
## Предлагаемое устранение
adopt_equal_rows: если тот же Arc, ничего; если deeply equal, заменить current Arc на incoming (не reset ListState/cursor/folds/layout notify); guide weak rebinding только если относится именно к предыдущим равным rows. Если payload изменился, весь старый путь неизменён. Old popup callbacks держат свой конкретный Arc<MenuItem> и корректно продолжают жить. Нет дополнительной копии/долгоживущего кэша. Exact Desktop Row, GuideMemo, adopt source и pinned schema tests5/5. Добавлен native GPUI test 3200 rows cursor/scroll/guide weak, old popup menu, ListState count; ещё не запущен в готовом бинарнике.
 
## Измерение
Exact actual wire, Rust -O pinned full Desktop schema. Three distinct pairs, each four equal refreshes; sampled peak Pss_Anon during parse + update, not whole app:
| rows | peak Pss_Anon KiB old→new | HWM KiB old→new | last after KiB |
|---:|---:|---:|---:|
|800|16188→12296|17404→13516|15532→12296|
|3200|64048→48212|65260→49424|64048→48212|
|8192|164780→123656|166032→124692|164780→98684|
8192 peak −40.16MiB. Exact requested owned Vec/String/menu lower bound old→new 800 6,904,510→3,456,263B;3200 27,606,910→13,807,463B;8192 71,584,302→35,796,159B (−34.13MiB, excludes allocator/map table). Old Vec Weak alive every baseline, expired every candidate. Immediate first replacement Pss_Anon decreases less (0.16/0.61/1.56MiB) because allocator retains freed pages; no false RSS claim. 
**Trade-off** first equal root update now destroys actual old rows: 800 1.24→3.30ms, 3200 6.50→11.72ms,8192 14.72→39.58ms. Baseline deferred actual freeing until later replacement/close. Steady complete root+Tree update medians 4.32→3.98 /16.56→16.13 /41.27→50.23ms, 8192 +22% noisy 3 pairs, parse excluded. This may cause visible frame stutter and needs proper native/real producer + CPU lifecycle test; no speed claims. Consider bounded off-UI deallocation only if it avoids unbounded retired queue and keeps ownership guarantee. 
Hashes fixture fe10f24c28b3787fb26a908acb1a3f4445d8c0273945d4f15d44d3794a52f29d; producer870bf64a663da729f553a043d69b9fe64d3386fc6501d484580bfe02a30b5e6d; adopt f5315ae2fbe06e9d4439f8502114b7718e031f21388c13ef7e9ed7f0410911cf; cycle18d9295455d67d4f1fe99c3cce5347d934d1811c4f5d3ee5cfc01a2e35a3fc02; cycles7866af1766c442c2cd8dd039a260a8ddeb59b534a3056c250bedec47d6d0ca2c; tests2c9397032b2647c77056d6d5269584c0fad1cc67a28b2f4f5b4febb80edd7bd4.
Native actual detached e427 + independent other DOT/width hold in build, run exact equal_republished_tree_releases_old_rows_without_resetting_the_view. Pending actual GUI allocator/CPU. Do not count yet.
