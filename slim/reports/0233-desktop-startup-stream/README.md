# 0233 — Reuse the event batcher at Desktop startup

Desktop `784ffa11ba26cd473255d6d8e60df826ae03de1f`; patch SHA-256 `bf056b7058791d00d292d3c43e1d91ef68e1572d206bb039393432dbeaef8e52`. The initial fold and live reader use the same 256-event batch limit instead of two independent drain implementations and an extra Vec adapter. Startup still does not await an empty receiver and does not consume beyond the limit. Product −7, tests −4; the explicit startup FIFO test was moved to the common batcher.

Headless comparison with real async-channel 2.5.0 and TextRun: 7/7 each, 576 identical traces per side. Extracted bootstrap exercised with observers, including an empty application and its metrics call. This is not a live GPUI or frame-time test.
