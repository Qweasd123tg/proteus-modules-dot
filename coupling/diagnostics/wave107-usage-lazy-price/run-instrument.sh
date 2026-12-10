#!/usr/bin/env bash
set -euo pipefail
export CARGO_PKG_VERSION=0.1.0
python3 instrument.py
SDK=$(find "$DEPS" -maxdepth 1 -name 'libproteus_extension-*.rlib' -print -quit)
for v in before after stack-before stack-after; do
  rustc +1.95.0 --edition 2024 -Dwarnings --test -L "dependency=$DEPS" --extern "proteus_extension=$SDK" "$v/probed/main.rs" -o "$v/instrumented"
  lazy=0; if [[ $v == *after ]]; then lazy=1; fi
  EXPECT_LAZY="$lazy" "$v/instrumented" synthetic_report_liveness_and_count --nocapture >"$v/probed.log"
  grep '^wire:' "$v/probed.log" >"$v/wires.jsonl"
  grep '^count:' "$v/probed.log" >"$v/counts.txt"
done
cmp before/wires.jsonl after/wires.jsonl
cmp stack-before/wires.jsonl stack-after/wires.jsonl
if EXPECT_LAZY=1 before/instrumented synthetic_report_liveness_and_count >ownership-negative.log 2>&1; then exit 1; fi
grep 'price-only lookup count' ownership-negative.log
