# Tighten existing Analysis disclosure text without cloning the whole value

Use the same consume-and-tighten pattern as the existing styled text path.
Borrowed text keeps one owned copy; already-tight owned text stays as is.
Pretty-JSON strings where the serializer reserved extra capacity no longer
allocate a new full body just to trim capacity. Disclosure open/closed status,
layout, JSON fields/order/shape, and session data untouched.

23 native unit tests before/after. 48 real loopback page frames exactly
identical (21,078,729 bytes per side) and 96 ordered GETs identical. Focused
System allocator probe on this machine: 512 KiB inert JSON value, requested
live peak of the disclosure-building stage 1,573,272→1,048,772 bytes;
1 MiB case 3,146,136→2,097,348. The shrink happened in-place for the measured
cases. Allocation request volume counting realloc size is unchanged; borrowed
and tight-owned controls same. No PSS, endpoint latency, lazy loading, closed
body IPC bytes reduction, or display claim.

Применение: git am 0001-analysis-keep-owned-disclosure-text.patch
База: 4cf29295e66296290d2fa672482c071ce99249d9
Коммит: 60e636bc88fdfaf2cb2a5b29f70da978ddf1ed34
Дерево: d1226a65823172f5ca50ae99522e3a8ec1f61251
Компонент комплекта: extensions
