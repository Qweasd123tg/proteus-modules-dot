"""Compare both smoke HTTP helpers through the same inert request sequence."""
from functools import partial
from hashlib import sha256
import importlib.util
import io
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch
from urllib.error import HTTPError


def load(version):
    scripts = Path(version).resolve() / "scripts"
    spec = importlib.util.spec_from_file_location(version, scripts / "smoke_portable.py")
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(scripts))
    try:
        spec.loader.exec_module(module)
    finally:
        sys.path.pop(0)
    return module


def run(version):
    smoke = load(version)
    origin = "http://127.0.0.1:1234"
    token = "fixture-token"
    sequence = (
        ("/health", None, False),
        ("/sessions", None, False),
        ("/resume", {"id": "fixture"}, True),
        ("/history?session_dir=%2Ffixture", None, True),
        ("/send", {"text": "sample"}, True),
        ("/history?session_dir=%2Ffixture", None, True),
        ("/shutdown", {}, True),
    )
    count = 0
    requests = []

    def open_fixture(req, *, timeout):
        requests.append((req.full_url, req.get_method(), req.headers,
                         req.data.decode() if req.data is not None else None, timeout))
        if req.full_url.endswith("/sessions"):
            raise HTTPError(req.full_url, 401, "fixture refusal", {}, None)
        if req.full_url.endswith(("/health", "/shutdown")):
            return io.BytesIO()
        return io.BytesIO(b'{"ok":true}')

    def build(proxy):
        nonlocal count
        assert proxy.proxies == {}
        count += 1
        return SimpleNamespace(open=open_fixture)

    results = []
    with patch.object(smoke.urllib.request, "build_opener", side_effect=build):
        request = (smoke.requests_to(origin, token) if hasattr(smoke, "requests_to")
                   else partial(smoke.request, origin, token))
        for path, body, auth in sequence:
            try:
                results.append(request(path, body, authenticated=auth))
            except HTTPError as error:
                results.append({"error": error.code})
    event_hash = sha256(json.dumps([requests, results], sort_keys=True).encode()).hexdigest()
    print(version, "openers", count, "requests", len(requests), "fixture_sha256", event_hash)
    return count, requests, results


before, after = (run(version) for version in ("clean", "tree"))
assert before[0] == 7 and after[0] == 1
assert before[1:] == after[1:]
