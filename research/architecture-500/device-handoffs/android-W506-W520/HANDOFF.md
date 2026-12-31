# W506/W520 device gate: invocation checklist (future authorized test only)

**Not executed. HOLD, no numbered patch.** Full fixture and measurement rationale: RUNBOOK.md. This checklist is for a dedicated, disposable synthetic test phone and paired test Desktop. Do not use the owner's real phone/chats, real provider credentials, app binding, files, or traces. A separate Android user alone is not installation isolation: a package update can replace shared app code. Prefer a dedicated physical phone; emulator evidence is functional only. Require explicit authorization for device access, APK installation/update, file upload, and any local forget action. If adb is not already authorized, stop and have the owner arrange access. Never root, uninstall, clear app data, downgrade, revoke access, or change device settings.

## 1. Confirm preconditions and identity

- Android actual base 11f74d3392d860ec3059b56e142a620bb7694d55, Desktop 640c101dd84a7333fa5d7c69e92f236d7501d243. Record exact composed DOT patch IDs/source hashes and APK SHA256; API29+, Vulkan1.1, ABI compatible. Use existing pinned toolchain, no pin/build/shared-Forge changes.
- Test account only, empty synthetic drafts, no production backend/provider/billing. APK already installed if possible. If later authorized to update the dedicated installed test APK, first verify exact same signer, ABI and compatible versionCode with local Android Build Tools `apksigner verify --print-certs "$APK"` and installed test APK metadata/certificate; mismatch/unknown signer stops. No install command is part of this checklist. Never expose private signing keys or connection tokens.
- Host shell below is Bash. All adb calls explicitly target the preapproved fixture serial. Output remains local and private; redact serial, filesystem paths, and host/device identifiers before publication.

```bash
set -euo pipefail
umask 077
: "${ANDROID_SERIAL:?Set only the authorized dedicated fixture serial}"
ad() { adb -s "$ANDROID_SERIAL" "$@"; }
[[ "$(ad get-state)" == device ]]
OUT="$(mktemp -d "$PWD/proteus-device-gate-XXXXXX")"
PKG=dev.proteus.gpuilab
ad shell getprop ro.product.model > "$OUT/model.txt"
ad shell getprop ro.product.cpu.abi > "$OUT/abi.txt"
ad shell getprop ro.build.version.sdk > "$OUT/api.txt"
ad shell dumpsys package "$PKG" | grep -E 'version(Name|Code)=' > "$OUT/version.txt"
ad shell perfetto --query > "$OUT/trace-sources.txt" || echo "Perfetto unavailable"
ad shell dumpsys thermalservice > "$OUT/thermal-start.txt" || true
ad shell dumpsys battery > "$OUT/battery-start.txt" || true
# Only after the dedicated fixture is prepared:
ad shell am start -W -n "$PKG/.LabActivity" > "$OUT/activity-start.txt"
PID="$(ad shell pidof "$PKG" | tr -d '\r\n')"
[[ "$PID" =~ ^[0-9]+$ ]] || { echo 'Expected one app PID'; exit 1; }
printf '%s\n' "$PID" > "$OUT/pid.txt"
```

Keep this shell alive; do not start/stop the app during the W506 retention sequence. Open the synthetic session and verify actual authenticated visible content via UI (Activity launch ≠ content ready).

## 2. W506 source data integrity and upload

Generate fixtures with the RUNBOOK.md Python block locally: 20 deterministic distinct 5,138,022-byte files plus 4 edges. Verify exact set, lengths and manifest before any upload; use a fresh unique directory to avoid overwriting anything.

```bash
FIX="$PWD/fixture-attachments"
(cd "$FIX" && sha256sum -c --strict SHA256SUMS)
python3 - "$FIX" <<'PY'
import hashlib, pathlib, sys
root = pathlib.Path(sys.argv[1])
spec = {f'{i:02}/attachment.bin': 5138022 for i in range(1,21)}
spec.update({'edge/at-limit.bin':5242880,'edge/over-limit.bin':5242881,
             'edge/small.bin':4096,'edge/empty.bin':0})
actual = {}
for line in (root/'SHA256SUMS').read_text().splitlines():
    sha, name = line.split('  ', 1)
    assert name in spec and name not in actual
    p = root/name
    assert p.is_file() and not p.is_symlink() and p.stat().st_size == spec[name]
    assert hashlib.sha256(p.read_bytes()).hexdigest() == sha
    actual[name] = sha
assert actual.keys() == spec.keys()
assert len(set(actual[f'{i:02}/attachment.bin'] for i in range(1,21))) == 20
print("24 verified synthetic files; payload of 20 = 102,760,440 bytes")
PY
# Upload ONLY after approval and dedicated fixture identity checked above.
TAG="$(date -u +%Y%m%dT%H%M%SZ)-$$"
REMOTE="/sdcard/Download/Proteus-W506-$TAG"
ad shell mkdir "$REMOTE" # unique directory; fails if already present
while read -r sha rel; do
    ad shell mkdir -p "$REMOTE/${rel%/*}"
    ad push "$FIX/$rel" "$REMOTE/$rel"
    remote_sha="$(ad shell sha256sum "$REMOTE/$rel" | tr -d '\r' | awk '{print $1}')"
    [[ "$remote_sha" == "$sha" ]] || { echo "Device fixture digest mismatch: $rel"; exit 1; }
done < "$FIX/SHA256SUMS"
printf '%s\n' "$REMOTE" > "$OUT/fixture-remote-path.txt"
```

If shell checksum utility is absent/denied, stop the integrity gate rather than rooting; verify imported content with the synthetic receiver or other already-authorized, read-only method. Use SAF picker manually when no proven accessibility automation exists. No arbitrary user file reads.

## 3. Sample and validate

In the original shell:
```bash
sample() {
    local label="$1" current n
    [[ "$label" =~ ^[a-zA-Z0-9_-]+$ ]] || return 1
    current="$(ad shell pidof "$PKG" | tr -d '\r\n')"
    [[ "$current" == "$PID" ]] || { echo 'App restarted: discard this pair'; return 1; }
    for n in 1 2 3; do
        [[ "$(ad shell pidof "$PKG" | tr -d '\r\n')" == "$PID" ]] || return 1
        printf '%s %s\n' "$(date -Iseconds)" "$PID" > "$OUT/$label-$n.meta"
        ad shell dumpsys meminfo "$PID" > "$OUT/$label-$n.meminfo"
        ad shell cat "/proc/$PID/smaps_rollup" > "$OUT/$label-$n.smaps" 2> "$OUT/$label-$n.smaps-error" || true
        sleep 2
    done
    [[ "$(ad shell pidof "$PKG" | tr -d '\r\n')" == "$PID" ]]
}
# Invoke at each matched stable stage (same empty control screen, no SAF/IME).
sample A1-0
```

W506: 21 synthetic idle chats, same switch count/order and 10s fixed settle, A/A file-free, 4KiB control, 4.9MiB stress; sample exactly 0/1/5/10/20 inactive attachments and after discard. Repeated A/A+B (prefer 7 bracketed pairs), hold PID and temperature/viewport/account state; report logical bytes, measured TOTAL PSS/Native Heap/Graphics, anonymous PSS only if smaps explicitly reports it, switch latency, private-file bytes if applicable. Shell meminfo is outside trace/timed interval. Verify all 20 restored SHA256 values via synthetic receiving backend, same-name disambiguation, empty text upload, at-limit/+1/empty, cancel/late callback, original test-source modification, deterministic interrupted-send/recovery/ACK; no model/provider calls. If receiver or recovery fixture missing, mark those checks unverified. Local forget only as separately authorized destructive test on disposable synthetic binding; no remote revoke and no use of old real drafts.

W520: use exact existing loopback test-derived synthetic Core stimulus from RUNBOOK.md. There is no pure adb stimulus; context reads are demand-triggered and rate-limited, not periodic. Before trace confirm completed child and unchanged projected ≤100 rows from 5k chat, reliable watch/epoch/cursor, counters classify event vs projection publishes, Inbox retire/take/errors, stable/rebuilt rows, remeasures/notify/render root vs child and semantic field equality. Count actual accepted/coalesced N, same matched idle/control windows with visible changes, approval/detail/ACK/error/reconnect. Never skip action/deferred/error effects based solely on State equality. When the verified test driver exists and approved Perfetto trace config is saved as `gate.pbtxt`, use explicit unique trace path (remove unsupported optional sources consistently):

```bash
# Second terminal: run diagnostic exercise while this trace is collecting.
TAG="$(date -u +%Y%m%dT%H%M%SZ)-$$"
CFG="/data/local/tmp/proteus-$TAG.pbtxt"
TRACE="/data/misc/perfetto-traces/proteus-$TAG.pftrace"
ad push gate.pbtxt "$CFG"
ad shell perfetto --txt -c "$CFG" -o "$TRACE"
ad pull "$TRACE" "$OUT/"
sha256sum "$OUT/proteus-$TAG.pftrace"
```

Use trace clock-aligned stage markers and actual process/surface identity, verify zero material loss/discard and sufficient capture span, A/A trace overhead, and compare untraced controls. If no FrameTimeline source, no FPS/frame claim; if smaps denied, not anonymous PSS evidence. A notification is not proof of GPU paint. Synthetic 256 context revisions are not verified real frequency. Preserve binding/privacy and don't upload raw traces, fixture data, keys or logs to DOT. Export only aggregate report, counts, exact hashes and limitations. Remove only the generated unique fixture paths after verification and explicit approval, never a parent/shared directory.

**Decision:** If either fixture/physical device not available, or identical semantics and stable material gain not proven with ordinary controls, leave HOLD. This document alone introduces no app change, test result, patch or count.
