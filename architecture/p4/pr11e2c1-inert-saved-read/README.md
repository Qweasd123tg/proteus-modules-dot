# P4 / E2c1: Read saved history without constructing execution services

A verified saved read keeps the genuine loaded profile and its exact
identity, permissions, and resolved tool-boundary fingerprint. It has
its own inert assembly: no model, tools, hooks, workflow or ordinary
session-storage launcher is retained or discovered. The executable
assembly and its ordinary resume path are unchanged. The required
`role_path: []` now represents the physical root profile exactly; an
empty path is never a wildcard, and an empty role name is still invalid.

Apply 0001 to E2b Core d4572644833807d8856a6118fc6dae394776adef.
Apply 0002 to E2a Modules 87d29163a4b0ee79dc5bcfdb9f1b163549278ba9.
Build the matched Modules executable with private-owner-resolution and
record its SHA-256. For the test-only Modules libtest, also apply the
E2b fixture patch and 0003 in that order. Build the exact Core libtest
with private-conversation and PROTEUS_E2C1_WORKER_SHA256 set to the
matched worker pin. Run the controller with those three pinned
executables and the previous unchanged E0b/E2a helper scripts.

This remains a private, explicitly admitted route for opening already
committed, bounded histories. It does not switch ordinary CLI/Desktop
to the route, publish a production ownership change, or enable sending
and continuation. The legacy worker still verifies ownership with the
existing lock/SQLite machinery.

Native results: all six combinations (nested, root, and root with a
configured model/workflow, each on JSONL and SQLite) passed. Across them,
60 protected reads agreed with the preserved history and original IDs;
the execution sentinel never ran, sends were refused, and ordinary
siblings still opened. All data files and path inventories were equal;
the existing PID text changed in the three verified lock files per
case, as in E2b. Three focused libtests passed, plus the assembly and
selected-startup groups (10 and 3 passes with one overlap). This is
not a full test suite or a portable/Desktop run.

Core tree `89423f2d1dadbd37396c19bca39417d8cf4d9f31`;
Modules worker tree `cc43cb249861acc9559c63f9d2f965218ecfbfea`;
Modules test fixture tree `5dcbd57806aceb29821b69504603267ff3279468`.
