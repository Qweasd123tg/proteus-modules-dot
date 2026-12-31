# Android device gate, W506/W520 — not run

Source: Proteus-android HEAD 11f74d3392d860ec3059b56e142a620bb7694d55; no AGENTS.md in that tree. Read composed source, no app edits or builds. Desktop 640c101dd84a7333fa5d7c69e92f236d7501d243. Use a dedicated synthetic paired test Desktop and disposable test phone, never live chats/drafts. A separate Android user/profile alone is not installation isolation; see HANDOFF.md for the approved-device and signing gates. Record exact commit + accepted DOT patch list and binary SHA, model/ABI/OS/refresh-rate/power/thermal state. Emulator is a useful functional gate but not a physical Vulkan/CPU/PSS substitute. Do not uninstall, `pm clear`, alter GPU/thermal settings, root, or overwrite the owner's installation. The package `dev.proteus.gpuilab` is not debuggable by the current manifest; the "debug" signing key does not enable run-as. Preserve the original signing key and binding. Current APK version 0.2.20, Android ≥29/API 36 target, Vulkan 1.1. Future build uses existing pinned gpui-lab/apk.sh + SDK36, Build Tools36.1.0, NDK23.2.8568313, Rust1.100.1, Forge and JDK17+; do not modify pins. If test APK installation is approved, verify package/version/ABI/signing certificate with apksigner and use same-signature update only. A signature mismatch is a STOP, not an uninstall instruction.

## Minimum device observation (commands to run later, only on an authorized test device)

```sh
# Explicit adb SERIAL of synthetic fixture device; never select an ambiguous device.
export ANDROID_SERIAL='<fixture-device-serial>'
adb devices -l
adb shell getprop ro.product.model
adb shell getprop ro.product.cpu.abi
adb shell getprop ro.build.version.release
adb shell getprop ro.build.version.sdk
adb shell dumpsys package dev.proteus.gpuilab | grep -E 'versionName=|versionCode='
adb shell perfetto --query > perfetto-sources.txt
adb shell perfetto --help
adb shell dumpsys thermalservice > thermal-before.txt
adb shell dumpsys battery > battery-before.txt
adb shell am start -W -n dev.proteus.gpuilab/.LabActivity
adb shell pidof dev.proteus.gpuilab
# At each stable stage: same active screen, no keyboard/picker; record PID each time.
mkdir -p measurements
label=zero-active
pid="$(adb shell pidof dev.proteus.gpuilab | tr -d '\r')"
printf '%s %s\n' "$(date -Iseconds)" "$pid" > measurements/"$label".meta
# Three samples, not in timed UI/trace region.
for n in 1 2 3; do
    adb shell dumpsys meminfo "$pid" > measurements/"$label"-"$n".meminfo
    adb shell cat "/proc/$pid/smaps_rollup" > measurements/"$label"-"$n".smaps 2>measurements/"$label"-"$n".smaps-error || true
    sleep 2
done
```

Use a numeric single PID; if PID changed or app/background state differs reject pair. `smaps_rollup` may be denied by Android SELinux: don't escalate; report TOTAL PSS, Native Heap PSS, Private Dirty/Clean, SwapPss, Graphics where reported, never relabel TOTAL PSS as anonymous. Current README's four-second cold meminfo protocol compared an obsolete prototype, not actual current device app. Record am start-W and first actual authenticated visible content separately; use video/trace stage markers for gesture-to-visible (not activity launch). For cold/restart only on test process after intentionally discarding its test drafts; never force-stop during W506 retention sequence.

Perfetto example (verify device query advertises requested sources; drop unsupported optional sources explicitly; FrameTimeline available only on supporting devices/versions):
```textproto
buffers: { size_kb: 65536 fill_policy: DISCARD }
duration_ms: 180000
data_sources: {
  config {
    name: "linux.ftrace"
    target_buffer: 0
    ftrace_config {
      ftrace_events: "sched/sched_switch"
      ftrace_events: "sched/sched_waking"
      ftrace_events: "sched/sched_wakeup_new"
    }
  }
}
data_sources: {
  config {
    name: "linux.process_stats"
    target_buffer: 0
    process_stats_config { proc_stats_poll_ms: 1000 scan_all_processes_on_start: true }
  }
}
data_sources: {
  config { name: "android.surfaceflinger.frametimeline" target_buffer: 0 }
}
```
Run fixed-stage baseline and actual exercise under exactly the same config, A/A trace first; use unique remote filenames, e.g. `TOKEN=...; adb push gate.pbtxt /data/local/tmp/proteus-$TOKEN.pbtxt; adb shell perfetto --txt -c /data/local/tmp/proteus-$TOKEN.pbtxt -o /data/misc/perfetto-traces/proteus-$TOKEN.pftrace; adb pull /data/misc/perfetto-traces/proteus-$TOKEN.pftrace measurements/`. Start exercise while foreground trace running in second host terminal. If unavailable/denied, keep meminfo and supported counters only, no frame-time claim. Query trace processor's schema and trace stats for loss/discard. For a bounded completed stage window start/end in the same trace clock, e.g.:

```sql
SELECT p.name, SUM(MAX(0, MIN(s.ts+s.dur, :end_ns)-MAX(s.ts,:start_ns)))/1e6 AS cpu_ms
FROM sched s JOIN thread t USING(utid) JOIN process p USING(upid)
WHERE p.name='dev.proteus.gpuilab' AND s.dur>0
 AND s.ts<:end_ns AND s.ts+s.dur>:start_ns
GROUP BY p.name;
```

Replace placeholders using trusted numeric trace-window boundaries. FrameTimeline events need verified actual app/surface token, not all system frames. Report camera/display service work separately. Trace overhead can hide effects; repeat untraced CPU/PSS controls too. Do not expose any real user trace/logs or enable developer mode/root. Cleanup only files generated for the test, after measurements and hashes verified, and only with test-device authorization.

## W506: inactive attachment draft/recovery lifetime

Exact routes: Android `platform.rs:Pending::append_file`, `ui/link.rs:95-109,446-461`, `ui/mod.rs:93,136`, `submission.rs::Original/Submissions::{begin,interrupted,restore,acknowledge}`, `ui/composer.rs::discard_attachment`. MAX_UPLOAD_BYTES=5*1024*1024; file-only sends allowed. Existing Vec is bounded, moves into Arc; distinct files are independent buffers. No aggregate draft budget or authorized eviction. W506 tests **retained payload**, not suspected duplicate copy leaks.

Generate deterministic fixture-only distinct binary files locally (not real user data):
```python
import hashlib, pathlib
root = pathlib.Path('fixture-attachments')
root.mkdir(exist_ok=False)
length = int(4.9*1024*1024)  # 5,138,022 B, 20 = 102,760,440 B (about 98 MiB)
specs = [(f'{i:02}/attachment.bin', length) for i in range(1, 21)]
specs += [('edge/at-limit.bin', 5*1024*1024),
          ('edge/over-limit.bin', 5*1024*1024+1),
          ('edge/small.bin', 4096), ('edge/empty.bin', 0)]
with (root/'SHA256SUMS').open('w') as manifest:
    for relative, size in specs:
        path = root/relative
        path.parent.mkdir(parents=True, exist_ok=True)
        data = hashlib.shake_256(('W506-v1:'+relative).encode()).digest(size)
        path.write_bytes(data)
        manifest.write(f'{hashlib.sha256(data).hexdigest()}  {relative}\n')
```
Check fixture checksums locally. Copy to a unique fixture directory under shared Downloads via `adb push fixture-attachments /sdcard/Download/<unique-test-folder>` only when device owner has authorized test data. Use native SAF document picker to select files (manual or proven accessibility coordinates; don't assume GPUI exposes a uiautomator tree). Same leaf name across different directories tests identity not filenames. Confirm picker receives exact size and name. Use 21 synthetic idle sessions with equal short histories (20 attachment sessions + separate empty final control), no live model/API billing. Same session sequence for controls.

A/A: no file, switch through 21 chats twice, wait until current chat authenticated and UI stable; sample at 0/1/5/10/20 inactive chats from same empty control screen, fixed waits (e.g. 10s then 3 samples); matched A with 4KiB per inactive chat. Record session switches and watch/page counts. Stress: attach one of 20 distinct 4.9MiB files with empty text, switch away, repeat, leave separate empty control selected. Sample 1/5/10/20 inactive, not on the Android SAF picker. Repeat same order cold/synthetic re-pair only between runs. Verify device still same PID, no LMK/ANR, all 20 draft markers present. Conditional logical payload ≈98 MiB before allocator/capacity/wire/cache; no predicted PSS equivalence.

Check exact restored file bytes for all 20 using fixture receiver or diagnostic counters (aggregate digest for synthetic files only), not merely attachment label. Returning to a chat must restore file with empty text; removing it affects only that chat. At-limit accepted, +1 and empty rejected with existing warning/previous attachment intact; cancel/late callback must not replace new owner; distinct same-name files preserve separate bytes. Modify/delete the synthetic external source after successful import, verify saved bytes remain unchanged (not stale URI semantics). For interrupted-send recovery, only a scripted authorized test backend with delayed ACK/disconnect at deterministic stages and no provider calls; retain original, type later draft, recover old explicitly, preserve newer text/file, and ensure no duplicate send/retry. Verify timeout/denied/acknowledged state and IDs using fixture receiver. If no such fixture, mark these checks pending, don't simulate via disconnecting a real conversation.

After restore verification, discard attachments on each test chat through UI, sample same control; allocator need not release resident pages immediately even if logical live bytes drop. Reset only synthetic account via Panel::Forget -> "Удалить только на телефоне" (source explicitly says drafts and key are erased); compare paired vs unpaired separately because connection teardown changes memory, then re-pair test account. Local forget must clear all active/saved/recovery ownership; process restart baseline intentionally loses current in-memory drafts (do not invent persistence). Verify original data is never accidentally deleted. User/device owner must specifically authorize forget even on dedicated fixture; don't call remote revoke instead.

If baseline actual retained memory justifies an architectural patch: use private app-owned immutable file receipts, write once before release memory, one bounded active read/lease, exact SHA parity, same no-persistence semantics, cleanup on forget and process startup/crash. Android cacheDir can be evicted by system; not safe as sole unsent-draft copy. Private no-backup storage and failure/cleanup/encryption/privacy need independent review; no storing real payload in external/shared storage, no touching desktop.bin/Keystore pairing. Test disk-full/permission error before transfer, stale lease and forget races, not dropping old content after failed write. Count logical unique bytes/capacity and private on-disk bytes/page-cache alongside device memory/switch-send latency. No whole-app win from arithmetic or labels. Native A/A and A/B same device, repeated runs (prefer 7 alternating/bracketed batches), one-file ordinary controls no stable regression.

## W520: no-op context frames / mounted root

Correction to earlier report: Desktop `mobile/projection.rs:watch_context` is demand-driven, not a fixed 500ms poll. `View::apply` requests refresh on accepted SessionSnapshot, execution transition to inactive when previously running, or root TokenUsageUpdated; latter also updates usage and returns visible=true. Bounded request and projection queues coalesce; worker rate-limits refresh to ≥500ms; `follow` publishes any new Projection revision even if display fields equal. There is no public adb command that injects these revisions, and 256 revisions in idle are not a verified default workload. Existing Desktop `context_reads_require_support_coalesce_and_reuse_the_last_revision` test gives loopback fixture handshake (/context?view=usage then view=projection&since=UUID and null for unchanged); `child_pages_are_explicit_watch_bound_gets_with_private_revisions_and_nested_links` gives legitimate child cursor/watch fixture. Extend *temporary standalone/test producer* later, with approval, to supply synthetic sequential accepted SessionSnapshot or root usage events and /context projection revisions; maintain stream/seq/session addresses and true child handles, actual transport and pairing authorization. Avoid repeated baseline snapshots changing epoch; hold history cursor, stream and title fixed; keep usage values unchanged where supported. Every initiating event itself may publish a State, so distinguish event publish vs Projection publish. Do not disable authentication or fake undocumented commands. Synthetic measurement is conditional; actual incidence must be checked by counters during ordinary supported idle/run transitions.

Fixture: real synthetic 5k session with ≤100 projected tail rows (verify actual count), valid completed child visible in final tail. Alternate excluded IDs only outside projected tail, exact semantic State unchanged (including watch/epoch/cursors, all row flags/IDs/order, options/actions, title/context/usage/quota, f64 exact bits; State has no derived PartialEq). Keep archive-page context correctness: Desktop retains new projection for future archive queries even if currently projected State unchanged. Run root visible after quiet settle, then child foreground with root mounted. Use actual accepted/coalesced revisions count, N≤256, not assume 256 frames; each refresh at least 500ms -> ≥128s if all accepted. A 180s trace permits quiet pre/post only if all admitted near minimum; terminate when fixture logs completion or extend duration rather than silently truncate. Matched fixed windows A/A idle with no changes; compare no-op driver windows, visible context change, text/approval/input/detail success, child open/close and error/reconnect controls. If no loopback end-to-end test receiver or physical device, report pending.

Temporary same-build aggregate diagnostics, no per-frame payload logging: Desktop View.accept/context refresh requests/reads+revisions, projection-only publish vs event publish and exact full State field difference class; serialized frame bytes. Android remote parsed+validated State count, Inbox::publish swapped/retired old count, Inbox::take nonempty, errors/retry/deferred actions, root vs child render + notify, `Thread::replace_and_measure` stable_rows, `refresh_rows_from/finish_rows_refresh` projected count and exact list.splice/remeasure range length/anchor. Distinguish refresh call from actual expensive suffix rebuild: existing stable prefix can leave only Earlier row remeasure. Collect separate mounted-root/child frame timeline and CPU using commands above. Keep completed child inactive (no expected one-second active polling) to isolate root no-ops; active child control separate. Instrumentation should aggregate counters without logging/allocating per frame, use identical diagnostics A/A+B and trace markers at coarse stage boundaries. Do not interpret `cx.notify()` as one GPU frame without trace evidence. Preserve wake/error/ack/deferred/apply_detail even when State equal. Only propose local typed geometry-vs-action-impact skip if device profile shows material repeat; preserve activity clock, control/anchors/summary and hidden root reopening. Equal State may still need apply_deferred or other pending action, so equality alone not sufficient.

## Disposition

HOLD. No device accessed, no shell/device commands above executed, no builds or source edits. Current exact source remains composed Android 11f7. These are two test protocols and limitations, not new measurements or numbered architectural patches.
