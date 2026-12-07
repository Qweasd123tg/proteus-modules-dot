"""Extract and record the exact std-only E80 owner from the assembled candidate."""
import argparse
import hashlib
import json
from pathlib import Path

START = b"// OWNED_SEND_JOB_START"
END = b"// OWNED_SEND_JOB_END"


def one(lines, text):
    found = [n for n, line in enumerate(lines) if line.rstrip(b"\r\n") == text]
    if len(found) != 1:
        raise ValueError(f"expected one exact delimiter: {text!r}")
    return found[0]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paired_runner", type=Path, help="exact assembled Desktop paired_runner.rs")
    parser.add_argument("output_dir", type=Path, help="an existing empty reserved directory")
    args = parser.parse_args()
    original = args.paired_runner.read_bytes()
    lines = original.splitlines(keepends=True)
    start, stop = one(lines, START), one(lines, END)
    if stop <= start + 1:
        raise ValueError("owner slice is empty or reversed")
    exact = b"".join(lines[start + 1:stop])
    if (b"enum OwnedSendJob" not in exact or b"impl OwnedSendJob" not in exact
            or b"fn close_and_join" not in exact):
        raise ValueError("slice does not contain the expected owner and close")
    probe = Path(__file__).with_name("accept.rs").read_bytes()
    out = args.output_dir
    if not out.is_dir() or any(out.iterdir()):
        raise ValueError("cannot prepare into a missing or nonempty directory")
    for name, content in [("accept.rs", probe), ("owned_send_job.rs", exact)]:
        with (out / name).open("xb") as file:
            file.write(content)
    print(json.dumps({
        "paired_runner_sha256": digest(original),
        "owned_send_job_sha256": digest(exact),
        "test_source_sha256": digest(probe),
        "first_extracted_line": start + 2,
        "last_extracted_line": stop,
    }, sort_keys=True))


if __name__ == "__main__":
    main()
