"""Reproduce the existing two-frame discrepancy. A differing warm view must fail."""
import json
import sys
from wire_probe import case

def check(exe, math):
    if math:
        # The first paragraph alone reaches the limit of one rich_text widget.
        before = ("$ab$ "*256).ljust(1534,"x") + "\n\n$b$"
        languages = ["latex"]
    else:
        before = "a"*1534 + "\n\nb"
        languages = []
    source = before + "\n\n~~~rust\nx\n~~~\n\nTail"
    sent = [(source + " [^n]\n\n[^n]: note", languages), (source, languages)]
    frames, unequal = case(exe, sent)
    second = [json.loads(row)["root"]["children"] for row in frames.splitlines()[-2:]]
    names = [[node["id"] for node in children] for children in second]
    assert names[1]==["prose-0","prose-0-1536","code-0","prose-1"]
    slots = [sum(len(node.get("inlines",[])) for node in children) for children in second]
    if math:
        assert slots[1]==257
        if unequal:
            assert slots[0]==256 and "<p>$b$</p>" in second[0][0]["html"]
    print(exe, "math",math,"unequal frames:",unequal,"warm, fresh:",names,"slots",slots)
    return not unequal

if __name__=="__main__":
    assert sys.argv[1:]
    passed=[check(exe,math) for exe in sys.argv[1:] for math in [False,True]]
    sys.exit(0 if all(passed) else 1)
