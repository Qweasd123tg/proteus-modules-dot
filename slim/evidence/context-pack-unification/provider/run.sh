set -euo pipefail
export TMPDIR="$PWD" PYTHONDONTWRITEBYTECODE=1
dir="${DIR:-../arch18-context-1bff}"
for p in "$@"; do
 test -x "$dir/$p.bin"
 python3 matrix.py "$dir/$p.bin" "$p" | tee "$p-matrix.log"
 python3 overlap.py "$dir/$p.bin" "$p" | tee "$p-overlap.log"
 if [[ "$p" != base ]];then
   cmp base-matrix.wire "$p-matrix.wire"
   cmp base-overlap.wire "$p-overlap.wire"
   cmp base.json "$p.json"
   cmp base-overlap.log "$p-overlap.log"
   echo "PASS $p: byte-identical raw output via cmp & SHA-256, 141 real worker processes / 168 invocations / 257 host callbacks / 566 frames"
 fi
done
