# 0235 — Direct filters for extension invalidation in Desktop

Desktop `784ffa11ba26cd473255d6d8e60df826ae03de1f`, SHA-256 `f6f2bd8700753544f9d06b71ed737f4e1f1a6693563d5c447b90709aaba4258a`. The two invalidation signals pass the intended surface filter directly. This removes the Boolean dispatcher and three private forwarding methods (Preview had no callers). The same cache invalidation, deferred scheduling and recipient selection apply; Page and Document remain excluded. Product +13/−34.

2/2 isolated native tests and 2,048 matching traces on each side, covering sets of all seven surfaces, both signals, process availability and changing recipients between enqueue and deferred execution. The real match arms, app defer body, registry and invalidation source were used with observer handles/effect queue. No real GPUI, external process, or frame timing test.
