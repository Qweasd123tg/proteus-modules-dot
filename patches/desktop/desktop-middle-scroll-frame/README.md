# Run held middle-button scroll on the existing list frame callback

Desktop base `afe983453c216e8da50f6e935be5c788995b8ee4`.

The mounted chat previously queued middle-button movement during render and separately requested another full scroller notification. Move that input step before the existing per-frame wheel consumer so offset-only motion follows the existing list refresh path. Full notifications remain for follow-state or layout changes. No new timer and no self-rearming hidden views. Unmounted/ownerless fallback, pointer handling, deactivation, Escape and release are unchanged.

Targeted native fixture: 8 behavior tests before/after, with deterministic callback dispatch and real ListState. On 16 held ticks 32→16 callbacks, 17→1 full scroller notifications, motion starts on callback #1 instead of #2; unchanged trajectory after accounting for the removed wait. Held in deadzone: 19→1 draws, including initial draw. Mounted nested GPUI TestApp on the candidate: 5 tests each with retained rendering on/off, including 10 steady draw steps without forcing refresh and draining the pending step when hidden. The mounted fixture uses the same scheduler slice with a reduced wheel path, not a full application or physical Wayland/X11 FPS run.

Применение: git am 0001-desktop-middle-scroll-frame.patch
База: afe983453c216e8da50f6e935be5c788995b8ee4
Коммит: 69681e8f79005757fdb92529b783115adf0ce787
Дерево: e83456366fa332f5b6d21be5335bfa53020f3db5
Компонент комплекта: desktop
