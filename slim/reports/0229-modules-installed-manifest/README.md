# 0229 — One installed Modules manifest schema in packaging

Modules `cf544e6063cd434ccb28e4e56748aee6d0e74078`, SHA-256 `db0d62497bd7d59e6231669e63427815a59620c283020f67eca8f9c7a3b3ec80`. The Rust-module packager and dedicated OpenCode installer already use the manifest module. Move their common five mandatory fields and streamed hashing there. Each keeps its own publication/verification path and optional model_connections behavior: Rust can omit the field, OpenCode still includes an empty list. +17/−17 tooling only.

36 Python tests and 312 structural comparison cases on each side, 65,159 equal bytes. Includes installed and zipped manifests for all 22 packages using synthetic binaries, rejection of changed digest, and OpenCode success/failure cases. Clean Git apply/reverse. No Cargo, npm, network or real binary build.
