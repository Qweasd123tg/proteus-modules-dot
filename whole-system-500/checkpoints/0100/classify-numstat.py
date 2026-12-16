import collections
import pathlib
import re
import sys

totals = collections.defaultdict(lambda: [0, 0, 0])
binary = []
for row in pathlib.Path(sys.argv[1]).read_text().splitlines():
    mode, repo, added, deleted, path = row.split("\t", 4)
    p = path.lower()
    if re.search(r"(^|/)(tests?|fixtures|benches|testdata|main_tests|test_model)(/|$)|(^|/)test_|(_test|_tests|\.test|\.spec)\.[^/]+$", p):
        group = "tests/fixtures by path"
    elif re.search(r"(^|/)(docs?|documentation)/|\.(md|rst)$", p):
        group = "documentation by path"
    elif re.search(r"(^|/)(\.github|scripts|build|ci)/|(^|/)(cargo\.toml|cargo\.lock|package\.py|makefile|justfile|build\.rs)$", p):
        group = "build/scripts/configuration by path"
    else:
        group = "remaining files (includes inline tests)"
    if added == "-" or deleted == "-":
        binary.append((mode, repo, path))
        continue
    for key in [(mode, group), (mode, "TOTAL")]:
        n,a,d = totals[key]
        totals[key] = [n+1, a+int(added), d+int(deleted)]
print("base\ttype\tfiles\tadded\tremoved\tnet")
for (mode, group), (n,a,d) in sorted(totals.items()):
    print(f"{mode}\t{group}\t{n}\t{a}\t{d}\t{a-d}")
print("Binary entries:",len(binary))
