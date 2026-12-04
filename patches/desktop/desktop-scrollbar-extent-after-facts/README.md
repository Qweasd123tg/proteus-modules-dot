# Commit scrollbar facts and extent in one native layout update

In a completed native list layout, commit the observations and prefix before
deriving the scroll track extent, then publish one mapping from those same
facts. The old path built a mapping with the pre-observation maximum, then
re-entered geometry refresh to correct it. Nothing skips a layout or changes
canonical row facts, readiness, ordinary anchor, held drag/seek height,
viewport/resize, released track, or selector. Actual fractional pixel
arithmetic and non-layout callers keep their former behavior.

Native mounted component TextView + mixed plain/rich/folded ListState and
ready/footer/resize/held-drag controls: exact A/B scenes, dimensions, thumb,
anchor, selection trace. 92 focused tests per A/B and retention on/off cell.
40 wheel cycles: retention on 42→40 refresh calls, 4→2 mapping rebuilds;
off 47→40, 14→7 rebuilds. Isolated stage median 2.491→2.039 μs on and
1.621→1.373 μs off; not a whole-frame or physical FPS measurement. Exact
native Desktop test sources metadata-only check also passed; full link and
hardware presentation not attempted. Strict both-order aggregate preflight.

Применение: git am 0001-desktop-scrollbar-extent-after-facts.patch
База: afe983453c216e8da50f6e935be5c788995b8ee4
Коммит: f34ae1dd9976a80aeb797e4a99e65d8ca0dc8653
Дерево: bbf8040bba7b4f33cabdd44b800163a278aed5b9
Компонент комплекта: desktop
