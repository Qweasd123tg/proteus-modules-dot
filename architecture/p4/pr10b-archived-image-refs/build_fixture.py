"""Build two *disposable synthetic* historical-only ImageRef cases on exact 05e inputs.

Usage: python3 -B build_fixture.py --archive /path/to/05e --verifier /path/to/verify.py
         --case /absolute/new-directory --historical intact|missing|corrupt
--archive is an unpacked, quiescent directory. Inputs are never opened for writing.
A pinned, standard-library verifier performs the original synthetic fixture staging.
"""
import argparse
import uuid
import binascii
from contextlib import closing
import hashlib
import importlib.util
import json
from pathlib import Path
import sqlite3
import struct
import sys
import zlib

VERIFIER = "04ddd68dbf9f8c43649749bc32526339e92dd9ba553418979e6e7c9fc97f198f"
ORIGINAL = "65e026af82b2281370223745ad5c8f35f71344c0bc35d2d00b35809c81f45d8a"
PRIOR_SEQ = 5
MODES = ("intact", "missing", "corrupt")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def alternate_png():
    # Fixed, self-contained 1x1 RGB image. Use a stored DEFLATE block so the seed
    # and thus its identifier stay identical across zlib releases.
    pixel = bytes((0, 34, 93, 201))  # filter 0, R, G, B
    block = b"\x78\x01\x01" + struct.pack("<HH", len(pixel), 65535 - len(pixel))
    block += pixel + struct.pack(">I", zlib.adler32(pixel))

    def chunk(tag, payload):
        return (struct.pack(">I", len(payload)) + tag + payload
                + struct.pack(">I", binascii.crc32(tag + payload)))

    require(zlib.decompress(block) == pixel, "invalid seed scanline")
    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", block) + chunk(b"IEND", b"")


def verified_module(p):
    require(p.absolute() == p.resolve() and p.is_file(), "invalid verifier path")
    require(sha(p.read_bytes()) == VERIFIER, "unknown 05e verifier version")
    spec = importlib.util.spec_from_file_location("pinned_05e_verify", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def image_refs(messages):
    return [part["payload"]["Image"]["image"] for msg in messages
            for part in msg["parts"] if "Image" in part["payload"]]


def folded(rows):
    """Strict for this exact append/checkpoint-only fixture, not a general session projector."""
    messages, revision, seen = [], 0, []
    for _, kind, value, _ in rows:
        if kind != "history_mutated":
            continue
        require(value["previous_revision"] == revision and value["new_revision"] == revision + 1,
                "history revision gap")
        incoming = value["messages"]
        require(isinstance(incoming, list), "invalid mutation")
        if value["mutation"] == "append":
            messages += incoming
        elif value["mutation"] == "checkpoint":
            require(incoming[:len(messages)] == messages,
                    "unexpected replacement of earlier visible messages in pinned checkpoint")
            messages = incoming.copy()
        else:
            raise ValueError("unsupported mutation")
        revision += 1
        seen.append((value["mutation"], revision))
    require(seen == [("append", 1), ("checkpoint", 2), ("append", 3), ("checkpoint", 4)],
            "unexpected synthetic history")
    require(len(messages) == 4 and [r["id"] for r in image_refs(messages)] == [ORIGINAL],
            "visible history is not the original four messages and one image")
    return messages


def mutate(v, archive, case, backend, mode, seed):
    alternate = sha(seed)
    require(alternate != ORIGINAL, "alternate PNG accidentally equals historical PNG")
    rel, _, session_id = v.shape(archive, backend)
    v.one(archive, backend, case, "prepare")  # exclusive copies, original pins, exact rows
    original, oldrows, _ = v.historical(archive, backend)
    s = case / f"http-{backend}" / rel
    dest = v.paths(s, backend)
    for f in dest:
        require(f == f.resolve() and f.is_relative_to(case) and f.is_file()
                and f.stat().st_nlink == 1, "not a private regular staged copy")
    journal, _, _, current_png = dest
    before = v.journal(s, backend)
    old_messages = folded(before)
    require([r[1] for r in before].count("model_request_recorded") == 2, "model request count")
    raw, kind, value, row = before[PRIOR_SEQ-1]
    require(kind == "model_request_recorded" and row["session_seq"] == PRIOR_SEQ,
            "pinned older model request missing")
    refs = image_refs(value["request"]["messages"])
    require(len(refs) == 1 and refs[0]["id"] == ORIGINAL and refs[0]["mime_type"] == "image/png"
            and Path(refs[0]["path"]).name == ORIGINAL, "expected exactly one typed ImageRef")
    # Preserve all other bytes including the historic locator prefix, record envelope,
    # message ID, other part IDs, MIME type, and name. Never dereference this recorded path.
    require(raw.count(ORIGINAL.encode()) == 2, "unexpected digest location count")
    [old_part] = [part for m in value["request"]["messages"] for part in m["parts"]
                  if "Image" in part["payload"]]
    # Content-addressed image changes are a genuinely distinct typed part.
    # Reusing the original canonical part id would be invalid even in a test.
    old_part_id = old_part["part_id"]
    new_part_id = str(uuid.uuid5(uuid.NAMESPACE_OID, "proteus synthetic historical fixture " + str(session_id)))
    require(raw.count(old_part_id.encode()) == 1, "unexpected prior image part identity count")
    changed = raw.replace(ORIGINAL.encode(), alternate.encode()).replace(old_part_id.encode(), new_part_id.encode())

    expected = json.loads(raw)
    payload = expected["entry"]["payload"] if backend == "sqlite" else expected["payload"]["value"]
    ref = image_refs(payload["request"]["messages"])[0]
    [part] = [part for m in payload["request"]["messages"] for part in m["parts"]
              if "Image" in part["payload"]]
    part["part_id"] = new_part_id
    ref["id"] = alternate
    ref["path"] = str(Path(ref["path"]).with_name(alternate))
    require(json.loads(changed) == expected, "unexpected mutation outside ImageRef and its new part ID")

    if backend == "jsonl":
        data = [r[0] for r in before]
        data[PRIOR_SEQ-1] = changed
        journal.write_bytes(b"".join(data))
    else:
        with closing(sqlite3.connect(journal.as_uri() + "?mode=rw", uri=True)) as db:
            with db:
                n = db.execute("UPDATE journal SET payload=? WHERE sequence=? AND record_id=? AND payload=?",
                               (changed, PRIOR_SEQ, row["record_id"], raw)).rowcount
                require(n == 1, "pinned SQL row not replaced")
            require(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "sqlite integrity")

    historical = current_png.parent / alternate
    require(not historical.exists() and not historical.is_symlink(), "unexpected existing historical seed")
    if mode != "missing":
        # Corrupt control is exactly the same length, but its content is not the expected digest.
        data = seed if mode == "intact" else bytes((seed[0] ^ 1,)) + seed[1:]
        with historical.open("xb") as fp:
            fp.write(data)
    require((mode == "missing" and not historical.exists()) or
            (mode != "missing" and historical.read_bytes() == data), "historical blob staging failed")
    require(sha(current_png.read_bytes()) == ORIGINAL, "current blob changed")
    now = v.journal(s, backend)
    v.check_rows(now, session_id)
    require(len(now) == len(oldrows) == 16 and
            [r[3]["record_id"] for r in now] == [r[3]["record_id"] for r in oldrows],
            "identities, counts or ordering changed")
    require([r[0] for r in now] ==
            [changed if i == PRIOR_SEQ else r[0] for i, r in enumerate(oldrows, 1)],
            "extra change in journal record bytes")
    require(folded(now) == old_messages, "current folded history changed")
    require([r["id"] for _, k, p, _ in now if k == "model_request_recorded"
             for r in image_refs(p["request"]["messages"])] == [alternate, ORIGINAL],
            "prior/current request mismatch")
    v.historical(archive, backend)  # re-read and check all original digests after the writes
    return dict(backend=backend, session_dir=str(s.relative_to(case)),
                journal=str(journal.relative_to(case)), historical_local_blob=str(historical.relative_to(case)),
                source_journal_sha256=v.PINS[backend][2], fixture_journal_sha256=sha(journal.read_bytes()),
                changed_record_seq=PRIOR_SEQ, changed_record_id=row["record_id"], records=16,
                history_revision=4, folded_messages=4, old_current_png_preserved=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--verifier", type=Path, required=True)
    ap.add_argument("--archive", type=Path, required=True)
    ap.add_argument("--case", type=Path, required=True)
    ap.add_argument("--historical", choices=MODES, default="intact")
    args = ap.parse_args()
    archive, case = args.archive.absolute(), args.case.absolute()
    require(archive == archive.resolve() and case == case.resolve() and archive.is_dir()
            and case != archive and not case.is_relative_to(archive)
            and not archive.is_relative_to(case), "source and destination must be separate canonical paths")
    v = verified_module(args.verifier.absolute())
    for backend in ("jsonl", "sqlite"):
        v.historical(archive, backend)
    case.mkdir(mode=0o700)  # deliberately fail closed on an existing or partially built case
    seed = alternate_png()
    builds = [mutate(v, archive, case, b, args.historical, seed) for b in ("jsonl", "sqlite")]
    print(json.dumps(dict(historical=args.historical, historical_sha256=sha(seed),
                          historical_bytes=len(seed), current_sha256=ORIGINAL, cases=builds), indent=2))


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    main()
