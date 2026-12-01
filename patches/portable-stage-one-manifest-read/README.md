# Validate staged extension manifests once

The final portable validation used to reopen and parse each extension manifest after checking the release metadata, manifest shape and runnable executable. Now both final checks use the same manifest read by `read_record`. Compatibility is still mandatory on the finished staging directory before publication, not on an older repairable input base. Protocol is still checked before supported features. Existing executable, provenance, staging, lock and rollback checks remain in place.

Base: Desktop `1cc3cdb4008e92975c3044c3ced6992720482076`. Strict indexed forward and reverse application verified.

186 Desktop script tests passed. In the real `portable.main --reuse-binaries --no-archive` path with 14 packaged extension manifests and inert executable fixtures, manifest reads on the final stage fell from 28 to 14. The resulting package matched the input byte-for-byte on files and modes in both runs. No GUI was run; these are file-read counts, not a time or memory measurement.

To repeat, run `python3 check-stage-reads.py DESKTOP_CHECKOUT EXTENSION_PACKAGES` on both source trees.
