#!/usr/bin/env bash
set -euo pipefail
test -d recovery/pr11e2e60-preferred-native
flock -w 120 recovery/native.lock bash -ec '
  python3 -IB recovery/pr11e2ep-stop-stand/fixture-space.py free
  trap "python3 -IB recovery/pr11e2ep-stop-stand/fixture-space.py restore" EXIT
  python3 -IB recovery/pr11e2e60-preferred-native/preferred.py --disposable-preferred
'
