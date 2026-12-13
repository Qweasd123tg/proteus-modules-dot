"""Python 3.11+, use with the existing Dot verify_trace.py. No real binary or network."""
import hashlib
import json
import runpy
import sys
import tempfile
from pathlib import Path

if not __debug__:
    raise SystemExit("Run without -O")

verifier, before, after = map(Path, sys.argv[1:])
assert hashlib.sha256(verifier.read_bytes()).hexdigest() == "88e847af87bfc2ed9fb4b74328f358636f15b1c5ed361c93535eec082208b15f"
trace = runpy.run_path(str(verifier))
exercise, counts = trace["exercise"], trace["counts"]
assert before.read_bytes().split(b"def send(")[0] == after.read_bytes().split(b"def read_history(")[0]
assert before.read_bytes().split(b"def main():")[1] == after.read_bytes().split(b"def main():")[1]
old, old_stdout = exercise(before)
new, new_stdout = exercise(after)
assert list(old) == list(new) and old == new and old_stdout == new_stdout
report = json.loads(new_stdout)
assert list(report) == ["sha256", "jsonl", "sqlite"]
for lane in ["jsonl", "sqlite"]:
    assert report[lane] == {"retired_journal_rejected": True, "unchanged": True, "cold_resume": True,
                             "verified_images": 2, "tool_and_hook_after_restart": True}
    assert [x[1] for x in new[lane] if x[0] == "startup-cache"] == [[False], [False]]
failures = 0
for lane in ("jsonl", "sqlite", "tool"):
    faults = ["restart", "cache", "page", "lost-history", "journal"]
    faults += (["effect", "hook", "binary"] if lane == "tool" else
               ["listed", "accepted", "changed", "converted", "png"])
    for key in faults:
        old_site = exercise(before, (lane, key))
        new_site = exercise(after, (lane, key))
        assert new_site == [old_site[0], old_site[1].replace(", active=True", "")], (lane, key, old_site, new_site)
        failures += 1
assert failures == 28

def reject_bad_photo(script, legacy):
    app = runpy.run_path(str(script))
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        image, identity = app["IMAGES"][0], app["DIGESTS"][0]
        old_path = folder / "images" / identity
        old_path.parent.mkdir()
        old_path.write_bytes(image)
        correct = folder / ".conversation" / "images" / identity
        correct.parent.mkdir(parents=True)
        correct.write_bytes(image)
        rows = [{"images":[{"id":identity, "path":str(old_path)}]}]
        (folder / "session.json").write_text(json.dumps({"session_id":"current"}))
        (folder / ".storage-cache-test.json").write_text(json.dumps({
            "source":{"session":{"session_id":"current"}},"value":rows}))
        def request(url):
            if url.startswith("/history/page?"):
                return {"start":0, "total":1, "messages":rows}
            return rows
        try:
            app["read_history"](request, folder, **({"active":True} if legacy else {}))
        except AssertionError as exc:
            frame = exc.__traceback__.tb_next
            assert frame and not frame.tb_next and 'image.pop("path")' in script.read_text().splitlines()[frame.tb_lineno - 1]
        else:
            raise AssertionError("accepted image outside Conversation")
    def not_expected(route, body):
        assert route == "/send" and body["images"][0]["name"] == "photo-0.png"
        return {"ok":True, "output":{"text":app["image_reply"]([])}}
    try:
        app["appended"](not_expected, Path("test"), [], "First photo", 1, attachment=0, **({"active":True} if legacy else {}))
    except AssertionError as exc:
        frame = exc.__traceback__.tb_next
        while frame.tb_next:
            frame = frame.tb_next
        assert 'image_reply(DIGESTS[:expected])' in script.read_text().splitlines()[frame.tb_lineno - 1]
    else:
        raise AssertionError("accepted missing provider image")

reject_bad_photo(before, True)
reject_bad_photo(after, False)
print("Same CLI traces and byte-identical reports; Lab + digest + CLI entry point unchanged.")
print("Matched fault pairs:", failures, "+ 2 (correct image bytes but legacy path; model omitted image)")
print("Per-side simulated calls:", counts(new))
