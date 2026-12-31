#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p w-draft-source/fixtures
p=w-draft-source/harness/probe
for sc in 'png-random 1200 1000 a.png' 'png8 3072 2048 b.png' 'png16 2048 1536 c.png' 'jpg 2048 1536 a.jpg' 'webp 1200 1000 a.webp' 'gif 1024 768 a.gif' 'png8 256 128 small.png'; do
 read -r mode w h file <<< "$sc"; taskset -c 4 "$p" generate "$mode" "$w" "$h" "w-draft-source/fixtures/$file"
done
convert w-draft-source/fixtures/a.png -define webp:lossless=true w-draft-source/fixtures/random.webp
python3 - <<'PY'
from pathlib import Path
p=Path("w-draft-source/fixtures")
for name in ["a.png","a.jpg","a.gif","random.webp"]:
  raw=(p/name).read_bytes()
  (p/("truncated-"+name)).write_bytes(raw[:-min(100,len(raw)//2)])
  corrupt=bytearray(raw);corrupt[len(raw)//2]^=255
  (p/("corrupt-"+name)).write_bytes(corrupt)
raw=(p/"a.jpg").read_bytes()
exif=b"Exif\0\0II*\0\x08\0\0\0\x01\0\x12\x01\x03\0\x01\0\0\0\x06\0\0\0\0\0\0\0"
(p/"exif6.jpg").write_bytes(raw[:2]+b"\xff\xe1"+(len(exif)+2).to_bytes(2,"big")+exif+raw[2:])
PY
