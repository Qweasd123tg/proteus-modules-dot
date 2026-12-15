from contextlib import contextmanager
import hashlib
import io
import json
import os
from pathlib import Path
import secrets
import sys
import tarfile
import tempfile
import time
import tracemalloc
from unittest.mock import patch

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / "scripts"))
import release_modules as release

VERSION = "0.2.1"
LIMIT = 128 * 1024
REQUIRED = ("bin/proteus", "bin/proteus-tui", "share/configs/config.toml",
            "share/install.py", "share/release-sources.json")

def digest(content):
    return hashlib.sha256(content).hexdigest()

def manifest(name, binary=b"tool", *, version=VERSION, pad=None):
    data = json.dumps({"id": name, "version": version, "command": [f"bin/proteus-{name}-module"],
                       "sha256": digest(binary)}, separators=(",", ":")).encode()
    if pad is not None:
        data += b" " * (pad - len(data))
    return (f"share/modules/{name}/module.json", data, 0o644)

def worker(name, payload=b"tool", mode=0o755):
    return (f"bin/proteus-{name}-module", payload, mode)

def required():
    return [(x, x.encode(), 0o755 if x.startswith("bin/") else 0o644) for x in REQUIRED]

def fixtures():
    a, b = manifest("files"), manifest("workflow")
    ws = worker("files"), worker("workflow")
    valid = [*required(), *ws, a, b, ("share/modules/workflow/licenses/NOTICE", b"fixture notice", 0o644)]
    yield "valid", valid
    yield "manifest-first", [b, a, *reversed(required()), *reversed(ws)]
    yield "limit", [*required(), manifest("files", pad=LIMIT), ws[0]]
    yield "over-limit", [*required(), manifest("files", pad=LIMIT + 1), ws[0]]
    yield "negative-name", [*required(), manifest("FILES"), worker("FILES")]
    yield "empty-module-inventory", required()
    yield "duplicate-module-manifest", [*valid, a]
    yield "non-regular-manifest", [*required(), ("share/modules/files/module.json", None, 0o755)]
    yield "invalid-version", [*required(), manifest("files", version=VERSION + "0"), ws[0]]
    yield "missing-worker", [*required(), a, b, ws[0]]
    yield "worker-hash", [*required(), a, worker("files", b"new fake data")]
    yield "worker-mode", [*required(), a, worker("files", mode=0o644)]
    yield "cli-error-first", [a, manifest("files", version=VERSION + "0"), ws[0], *required()[1:]]
    for name, data in (("invalid-json", b"{"), ("invalid-utf8", b"\xc8"),
                       ("not-a-json-object", b"[]"), ("deep-invalid", b"["*1500+b"]"*1500)):
        yield name, [*required(), (a[0], data, a[2]), ws[0]]
    yield "late-truncated", [*required(), (a[0], b"{", a[2]), ws[0],
                             ("share/configs/later-resource", bytes((i*17)%256 for i in range(35000)), 0o644)]

def bundle_fixture():
    # Real ELF bytes as opaque test payloads; this is not a built Proteus distribution.
    names = {"bin/proteus": "bash", "bin/proteus-tui": "tar", "bin/proteus-native": "python3.13"}
    contents = [(path, (Path("/usr/bin") / prog).read_bytes(), 0o755) for path, prog in names.items()]
    contents.extend(row for row in required() if row[0] not in names)
    for index, filename in enumerate(("find", "du", "grep", "ls", "sed", "sort", "cp")):
        content = (Path("/usr/bin") / filename).read_bytes()
        name = f"worker-{index}"
        contents.extend((worker(name, content), manifest(name, content, pad=6*1024), (
            f"share/modules/{name}/licenses/upstream/NOTICE", b"fixture license", 0o644,
        )))
    contents.extend((f"share/extensions/demo-{number}/extension.json", b"{}", 0o644)
                    for number in range(39))
    return sorted(contents)

def create_archive(path, entries, *, shorten=False):
    with tarfile.open(path, "w:gz") as archive:
        for name, payload, mode in entries:
            member = tarfile.TarInfo("Proteus/" + name)
            member.mode = mode
            if payload is None:
                member.type = tarfile.DIRTYPE
                archive.addfile(member)
            else:
                member.size = len(payload)
                archive.addfile(member, io.BytesIO(payload))
    if shorten:
        # Ordinary interrupted write on the same synthetic fixture, not executable data.
        with path.open("r+b") as output:
            output.truncate(path.stat().st_size - 260)

class Counter:
    def __init__(self, compressor, row):
        self.compressor = compressor
        self.row = row
    def decompress(self, data):
        result = self.compressor.decompress(data)
        self.row[0] += len(data)
        self.row[1] += len(result)
        return result
    def __getattr__(self, name):
        return getattr(self.compressor, name)

def observe(name, entries):
    with tempfile.TemporaryDirectory(prefix="split release fixture ") as directory:
        root = Path(directory)
        archive = root / "Portable.tar.gz"
        output = root / "outputs"
        output.mkdir()
        create_archive(archive, entries, shorten=name == "late-truncated")
        before = digest(archive.read_bytes())
        streams, outputs, capture = [], [], []
        get_read = tarfile._Stream._read
        original_open = Path.open
        def read(stream, size):
            if stream.mode == "r" and stream.comptype == "gz" and not isinstance(stream.cmp, Counter):
                row = [0, 0]
                streams.append(row)
                stream.cmp = Counter(stream.cmp, row)
            return get_read(stream, size)
        def opened(path, mode="r", *args, **kwargs):
            if path.parent == output and mode == "wb":
                outputs.append(path.name)
            return original_open(path, mode, *args, **kwargs)
        def tapped(self, size):
            chunk = tap_read(self, size)
            capture.append(len(self.data))
            return chunk
        context = getattr(release, "_ManifestBytes", None)
        tap_read = context.read if context else None
        result = ["ok"]
        started = time.process_time()
        peak = 0
        if name == "representative-fixture":
            tracemalloc.start()
        with (patch.object(tarfile._Stream, "_read", read),
              patch.object(Path, "open", opened)):
            try:
                if context is None:
                    release.split_release(archive, output, VERSION)
                else:
                    with patch.object(context, "read", tapped):
                        release.split_release(archive, output, VERSION)
            except (SystemExit, AttributeError, ValueError, RecursionError, tarfile.TarError, OSError) as exc:
                result = [type(exc).__name__, str(exc).replace(directory, "/TMP")]
        if tracemalloc.is_tracing():
            peak = tracemalloc.get_traced_memory()[1]
            tracemalloc.stop()
        elapsed = time.process_time() - started
        assert before == digest(archive.read_bytes())
        products = {p.name: [p.stat().st_size, digest(p.read_bytes()), p.stat().st_mode & 0o777]
                    for p in sorted(output.iterdir())}
        assert not capture or max(capture) <= LIMIT
        print(name, result[0], "read", len(streams), [r[1] for r in streams], "artifacts", len(products),
              "capture", max(capture, default=0), "peak-observed", peak, f"cpu={elapsed:.3f}", flush=True)
        return {"case": name, "result": result, "outputs": outputs, "products": products,
                "streams": streams, "capture": max(capture, default=0), "observed_peak": peak}

records = [observe(name, entries) for name, entries in fixtures()]
records.append(observe("representative-fixture", bundle_fixture()))
Path(sys.argv[2]).write_text(json.dumps(records, sort_keys=True, indent=0) + "\n")
