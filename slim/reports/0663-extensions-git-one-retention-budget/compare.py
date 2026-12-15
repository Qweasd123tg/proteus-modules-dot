"""Compare two release executables. Counts include process startup and preparation."""
import csv
import os
import resource
import statistics
import subprocess
import sys

left, right = sys.argv[1:]
if hasattr(os, "sched_getaffinity"):
    os.sched_setaffinity(0, {max(os.sched_getaffinity(0))})
writer = csv.writer(sys.stdout, lineterminator='\n')
writer.writerow(['pair','order','operation','entries','before_cpu_ns','after_cpu_ns',
                 'before_wall_ns','after_wall_ns'])


def cpu():
    r = resource.getrusage(resource.RUSAGE_CHILDREN)
    return r.ru_utime + r.ru_stime


for entries in [1, 8, 16]:
    for op in ["work", "history", "work_hit", "history_hit"]:
        count = 100000 if op == "work" else 50000 if op == "history" else 2500000
        pairs = []
        for pair in range(17):
            readings = {}
            for exe in ((right, left) if pair % 2 else (left, right)):
                start = cpu()
                data = subprocess.check_output([exe, str(count), op, str(entries)], text=True)
                elapsed_ns = (cpu() - start) * 1e9
                label, n, wall = data.strip().split()
                assert (label, int(n)) == (op, entries)
                readings[exe] = (round(elapsed_ns / count, 4), float(wall))
            if pair == 0:
                continue
            before, after = readings[left][0], readings[right][0]
            writer.writerow([pair, 'BA' if pair % 2 else 'AB', op, entries,
                             before, after, readings[left][1], readings[right][1]])
            pairs.append((before,after))
        before, after = map(statistics.median, zip(*pairs))
        diff = statistics.median(b - a for a, b in pairs)
        print(op, entries, f"{before:.1f} -> {after:.1f} cpu ns, paired Δ {diff:+.1f} ns",
              file=sys.stderr, flush=True)
