"""Use existing actual Cargo logs to prove the two fixture artifacts aren't shipping."""
from pathlib import Path
import hashlib
import json
import sys

# Expected both role manifests and build logs from the exact previous local run.
root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent.parent/"source/scripts"))
from paired_release import ROLES
from release_artifact import verify_cargo_artifact

sources = Path((root/"pr11e2fb-stand/temp-root").read_text().strip())
cases = {
    "core": ("core", "core-product-fed6f6ae.jsonl"),
    "worker": ("modules", "modules-product-be13b15c.jsonl"),
}
result = []
for role, manifest, binary, features in ROLES:
    checkout, trace = cases[role]
    contents = (root/"pr11e2e63-build"/trace).read_bytes()
    try:
        verify_cargo_artifact(contents.splitlines(), manifest=sources/checkout/manifest,
                              binary=binary, expected_features=features, expected_opt_level="3")
    except ValueError as error:
        if str(error) != "invalid or non-shipping Cargo features":
            raise
        result.append(dict(role=role, real_cargo_transcript_sha256=hashlib.sha256(contents).hexdigest(),
                           refusal=str(error)))
    else:
        raise AssertionError("fixture artifact was accepted for release")
print(json.dumps(result, sort_keys=True))
