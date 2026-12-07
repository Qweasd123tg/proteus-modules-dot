# P6: HTTP-fence parity on the linked Core

Exact Core tree `e670a2191d609b67217d59d967c0edbce3f9876c`, ELF SHA-256 `f9a77af47db05e20242a4152e14b7aaadf77ad4daec6625fc18fc3512bae3d49`, size 100,878,264 bytes. The actual build verification receipt SHA-256 is `0a2e4684bbce0b361588d0f6b7a63bb08be6c33b47403c1421a07019cc17f6ef`. Confirmed successful library and CLI build, full expected `df224f14 → 76d3b1b1 → e670a219` tree chain, matching version receipt, and 1,079 source blobs reverified. The binary was hashed independently of its receipt and by the suite before and after use.

Two existing localhost native scenarios, one run each on this exact build:

| Scenario | Result | Observations matching the linked `76d3b1b1` characterization |
|---|---|---|
| Owning HTTP shutdown | GREEN | HTTP ACK and exit within bound, exactly one terminal for A's child identity and correct cooperative callback, both descendants exited before cleanup, B wholly independent and one normal completion |
| Same-Core HTTP/SSE reconnect | GREEN | Same Core PID and session UUID, survived reconnect and preserved running generation, one terminal delivery after normal interrupt, independent B completed normally |

All strict owner assertions, terminal counts, and the full sanitized same-Core reconnect record compared equal to the preceding linked candidate. These records are not elapsed-time measurements, nor a new result for the late-registration fixture, process recovery, Desktop/Portable or whole P6.

The wrapper checks the prior suite and result bytes by SHA, replaces exactly its expected candidate tree and patch literals in memory with reversibility proof, and independently checks the **actual, unmodified** extended build chain in place of the old two-tree provenance check. The normal owner and reconnect logic stay pinned unchanged. As before, the separate reconnect verifier has only the two expected provenance literals (tree + ELF) mechanically replaced in a transient copy; actual behavior checks are identical.

```sh
python3 -B run.py --suite "$PRIOR_SUITE/run.py" --prior-run "$PRIOR_SUITE/candidate.json" \
  --oracle "$STRICT_ORACLE/verify.py" --owner-fixture "$OWNER_FIXTURE" \
  --reconnect-fixture "$RECONNECT_FIXTURE" --cli "$CORE" --reference "$REFERENCE" \
  --storage "$STORAGE" --core-source "$CORE_SOURCE" --scratch "$PRIVATE_SCRATCH" \
  --receipt "$BUILD_VERIFICATION_JSON" --version "$VERSION_JSON" \
  --elf "$EXPECTED_FENCE_ELF_SHA256"
```

Pre-create private scratch. Linux pidfds and loopback HTTP only; no real model, user session or product data. Native receipts contain no endpoint addresses, raw paths, real PIDs/UUIDs or tokens. Exit 0 only when both checks pass and match prior behavior, 3 for an observed RED when no infrastructure error occurred, 2 for provenance, fixture or parity failures.
