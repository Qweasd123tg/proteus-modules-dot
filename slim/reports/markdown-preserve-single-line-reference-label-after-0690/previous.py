"""Preserve prior routing/footnote behavior on both tested installation choices."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
from pathlib import Path
import sys

_, first, second, normal_before, normal_after, fixed_before, fixed_after = sys.argv
sys.path.insert(0, str(Path(second).resolve()))
# Older standalone harnesses synthesize a CLI for the fixture import.
sys.argv = [__file__, first, normal_before, normal_before, normal_before, fixed_before, fixed_after]
from equivalence import case, sequences
from boundaries import more

sets = [list(sequences()), list(more())]
for name, a, b in (("ordinary",normal_before,normal_after), ("footnote-fixed",fixed_before,fixed_after)):
    with ThreadPoolExecutor(max_workers=2) as pool:
        for seqs in sets:
            count = differences = length = 0
            digest = hashlib.sha256()
            for i,seq in enumerate(seqs,1):
                before = pool.submit(case, a, seq)
                after = pool.submit(case, b, seq)
                raw, unequal = before.result()
                assert (raw, unequal) == after.result(), (name,i)
                count += len(seq)
                differences += len(unequal)
                length += len(raw)
                digest.update(raw)
            assert name != "footnote-fixed" or differences == 0
            print(name, len(seqs), count, differences, length, digest.hexdigest(), flush=True)
