# P9 / PR22: Portable package metadata coherence

Pinned Desktop source: `85bfbe765abe8c43f08b4ad76935e7a767fe5012`. Eight exact script blobs were checked against Git object IDs before testing (see [source receipt](source-receipt.json)).

From that exact Desktop checkout:

```sh
PYTHONOPTIMIZE=0 python3 -B -m unittest discover -s scripts -p 'test_release_portable_compatibility.py' -v
```

[Python 3.12.16 result](compatibility.log): **34 passed, zero skipped**, 0.589 seconds. The real packaging logic exercised on inert fixtures rejects incompatible replacements without changing the installation, stages compatible replacements, and verifies metadata of the shipped tree rather than a separate source checkout. The launcher, builds and network are not exercised. Independent source inspection: all 14 manifests of pinned Extensions `f810494c64b658333c33f3bcc50181e1c7ec3a16` declare protocol 4; all 33 distinct features they require are in the 43-feature list of this Desktop.

No real archive was built, unpacked or launched. This is neither the Portable smoke nor evidence of shipped-binary provenance or permission to remove legacy adapters. PR22 remains open.
