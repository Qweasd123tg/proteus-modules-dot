# ARCH181 Desktop: one question-caption policy

The composer dock and the open question card each owned their own precedence and blank-caption rule and spelled the same fallback independently. The dock also copied a title or header before determining whether it was usable. Both now use one private title selector in user_input. It tests the borrowed server strings in priority order, preserves the exact nonblank text (no display trim), and materializes only the chosen caption. The dock uses its first question; the card uses its current, clamped page. An empty question list still allows a labelled dock button but never makes a card. A blank first header never promotes a later question in the dock.

The private dock Activity carries the already painted SharedString instead of converting every label at the final button. The neighboring permission label is identical static text, extension-supplied label is still the original String converted once, and the same faded_label method receives them. IDs, selection, captions from extensions, question/option identity, page, secret input, focus, changes to answers, submission/ACK, and async refresh are not edited. This is an ownership cut rather than a visual or timing change: +30/−30 physical lines, **−122 source bytes**, one policy instead of two and no clone of a rejected caption. No whole-app allocation, PSS, FPS or latency number.

## Evidence and scope

* Rust 1.100.1 compile of the exact dock mapping, title selection, selection state, question-card/pager selection expressions and request draft page/retain methods, using a typed headless string/button host. Uses real UserInput, Pending, and Approval DTOs; the relevant Core contract sources match the exact Desktop dependency pin. No native window, real accessibility/paint pass, edit operation, runtime reply, tool invocation or network.
* **14/14 per version** across six versions, including six original activity-dock state tests. **22,000 matching oracle traces per version**, SHA256 793daae21e39713e11159deb8538e22390162a6ef57ab1c23759aac340601828. Covers missing/title/header whitespace, very different first/current titles, preserved Unicode, duplicate captions, empty list, page beyond last, same-ID state after refresh and unrelated extension caption. Separate fixture verifies adjacent approval still has same title, icon category, ID, and order. Eight deliberately incorrect, compiling mutations caught: reversed precedence, display trim, accepting blanks, wrong page in each surface, wrong fallback, trimming extension, changing approval label.
* Exact strict check/apply/reverse and rustfmt on current, stock and the complete 93-entry archived stack through #0867. R18 optional correction commutes with the patch. No remote or original writes.

| Base | Before tree | After tree |
|---|---|---|
| Current Desktop 60b0612f74337388fe4d42dd172a5083cd7d6db6 | 533ca65d278b52f9e08f4aeec408af3a7e9cf884 | dc74b6d4e78e1264d8d91b754a486df5199a44c3 |
| Archived stock Desktop 8814d334d39484e34da734d324d1e34ff415cc53 | b7e3b625a3a151f6c00b9c3ae013cd2a61c04b64 | f816eba64390b55958fd831569fee435fde90426 |
| Exact Dot 9bffe22c99705fff0b6452272e3402965a45fb91 through #0867 | fc4b292cfe8c7841fe61962d54ee7d64b98077f3 | 80ebc807d0a874236a7c68434c687f68269a1d7b |
