"""Independent index/requests model, not a Rust or HTTP test."""
from itertools import cycle

def check(total, base, start, end, sizes):
    assert 0 <= start <= end <= total and 0 <= base <= total
    # Legacy: take the local prefix, then prepend entire verified pages.
    root = range(base, total)
    old = list(root[:max(end - base, 0)])
    old_calls = []
    before = min(base, end)
    for batch in cycle(sizes):
        if before <= start:
            break
        old_calls.append(before)
        prev = max(0, before - batch)
        old[:0] = range(prev, before)
        before = prev
    old = old[max(0, start - before):]
    # Window: only local overlap; when a page crosses start, keep its suffix.
    new = list(root[max(start - base, 0):max(end - base, 0)])
    new_calls = []
    for batch in cycle(sizes):
        if len(new) >= end - start:
            break
        before = end - len(new)
        new_calls.append(before)
        prev = max(0, before - batch)
        new[:0] = range(max(prev, start), before)
    assert old_calls == new_calls
    assert old == new == list(range(start, end))
    assert all(i == start + j for j,i in enumerate(new))
    assert len(new) == end - start
    return len(old_calls)

if __name__ == '__main__':
    n = calls = 0
    for total in [*range(33), 99, 100, 101, 211, 401]:
        points = range(total+1) if total <= 32 else sorted({
            v for v in [0, 1, 2, total//2, total-1, total, 49, 50, 99, 100, 101,
                        total-100, total-101] if 0 <= v <= total})
        for base in points:
            for start in points:
                for end in points:
                    if end < start:
                        continue
                    for batch in [(1,), (100,), (7, 4, 3, 99)]:
                        calls += check(total, base, start, end, batch)
                        n += 1
    print('Index-model comparisons:',n,'matching before values:',calls)
    print('Root rows copied under lock by source expression; not measured allocations.')
    print('total base start end old new')
    for total, base, start, end in [
        (50000, 0, 49999, 50000), (50000, 0, 49900, 50000),
        (50000,49950,49999,50000), (50000,49950,49900,50000),
        (50000,49950,0,100), (50000,49950,0,50000),
        (50000,0,50000,50000), (50000,0,0,50000)]:
        check(total,base,start,end,(100,))
        old = max(end-base,0)
        new = old - max(start-base,0)
        assert 0<=new<=min(old,end-start)
        print(total,base,start,end,old,new)
