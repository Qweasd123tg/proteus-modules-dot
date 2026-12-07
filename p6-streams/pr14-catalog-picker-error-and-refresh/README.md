# P6: catalog errors remain visible without corrupting local settings

Test-only loopback native Core witness (Core CLI SHA `d67a8c96234f7a3e2e3fb80a8f7137bcaecb1df9c695c4559243a2ca3b17b084`, tree `c80e7a31665448ef77307c746929a233d0cf151d`). Existing configured Python model exposes a catalog from a synthetic file, initially absent. The local settings read still shows the selected model and effort. Active catalog discovery shows an explicit error, not an absent-catalog fallback, and an attempted new selection fails without changing profile, journal or current model. Once the synthetic catalog appears, one new explicit read returns it.

No new retry or production change. This exercises app-level handling of a failing metadata provider; it is **not** proof that an immediate read while an old streaming process retires always succeeds. No external service, real model or GUI.

```sh
python3 -IB verify-catalog-picker.py CORE_SOURCE CORE_CLI REFERENCE_MODULE STORAGE_MODULE
```
