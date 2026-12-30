# DOT research — Vulkan ICD selection (not an application patch)

Source audit: `Proteus-desktop` `640c101dd84a7333fa5d7c69e92f236d7501d243` (refresh SHA and AGENTS.md on hardware before running). `sample_tree.py` was smoke-tested on a disposable shell only; no GPU was benchmarked. The purpose is to determine whether unused driver mappings explain real memory costs. Do not modify the installed app, driver configuration, vendor files, pins, or profile. Only launch a same-build synthetic benchmark in an isolated native display.

## 1. Inventory, read only

```sh
printf 'session=%s\n' "${XDG_SESSION_TYPE:-unknown}"
uname -r
for n in /sys/class/drm/renderD*; do
  [ -e "$n/device" ] || continue
  printf '%s pci=%s vendor=%s device=%s driver=%s\n' "${n##*/}" \
    "$(basename "$(readlink -f "$n/device")")" \
    "$(cat "$n/device/vendor")" "$(cat "$n/device/device")" \
    "$(basename "$(readlink -f "$n/device/driver")")"
done
for n in /sys/class/drm/card*-*/status; do
  [ -r "$n" ] && printf '%s %s\n' "$n" "$(cat "$n")"
done
# names only, not config values
printenv | cut -d= -f1 | grep -E '^(VK_|MESA_|WGPU_|DRI_PRIME|__NV_PRIME_RENDER_OFFLOAD|__GLX_VENDOR_LIBRARY_NAME|__EGL_VENDOR_LIBRARY_FILENAMES|GBM_BACKEND|LIBGL_|DXVK_)' || :
find /usr/share/vulkan/icd.d /etc/vulkan/icd.d /usr/local/share/vulkan/icd.d -maxdepth 1 -type f -name '*.json' -print 2>/dev/null
```

Confirm the **actual test compositor GPU** with its documented status/DRM fd (not merely `boot_vga`). With a user-identified compositor PID read only DRM descriptor targets:

```sh
for f in /proc/COMPOSITOR_PID/fd/*; do readlink "$f" 2>/dev/null; done | grep -E '^/dev/(dri/(card|renderD)|nvidia)' | sort -u
```

Match the actual connected screen and render node's PCI BDF; on a headless or virtual display, multi-GPU systems, mixed/offload, inaccessible fd / unestablished compositor GPU, user driver overrides, or software adapter, stop at inventory. Never choose a driver by vendor alone. User-configured XDG Vulkan directories and multiple 32/64-bit manifests may change selection. Use the installed manifest matching the test binary's architecture and adapter, inspect its library_path (read only), then verify its actual device/name/driver in an isolated child. Example check, not an instruction to use AMD universally:

```sh
file "$BIN"; command -v vulkaninfo
python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["ICD"]["library_path"])' "$ICD"
# Run in isolated native display only; baseline and selected child. Check GPU/PCI and Vulkan support.
vulkaninfo --summary > "$OUT/vk-A.txt"
env VK_DRIVER_FILES="$ICD" vulkaninfo --summary > "$OUT/vk-B.txt"
```

`VK_DRIVER_FILES` is a modern loader override; verify loader honors it. Never delete manifests, disable driver/sandbox checks or export an override globally. `VK_DRIVER_FILES` can override search paths and user settings: no B if pre-existing conflicting variables. For diagnostics only, not proposed production default. A process that does not initialize Vulkan using standard loader may not obey it. A dedicated diagnostic-only `VK_LOADER_DEBUG=driver` A/B can prove which manifest loaded; do not enable this in timed trials. Exact adapter identity and compatible surface rendering matter; software fallback or different physical GPU is **incomparable**, not a gain.

## 2. Baseline already optimized in Proteus

- `src/graphics.rs` called before threads in `src/main.rs`: on machines with one render node and NVIDIA driver present, selects NVIDIA Vulkan/EGL by default while keeping corresponding existing variables. Existing NVIDIA baseline may already have narrowed probes.
- `vendor/gpui-fast-wgpu/src/intel_vulkan.rs`, `.../wgpu_context.rs`: compositor PCI-verified direct Intel ANV, release only, respects explicit overrides and falls back if unavailable. Setting VK_DRIVER_FILES in B may intentionally disable direct driver loading, so B is a comparison of *effective routes*, not an isolated effect of selecting one manifest. Older `hasvk`/non-ANV implementations require their own validation. Record whether direct path ran; never replace a working path merely to reproduce Bambo results. No vendor edits requested.
- BamboUI historical benchmark compared unrestricted GPUI with restricted BamboUI. BamboUI itself changed PSS 121.9→26.8 MiB; this is not evidence Proteus can remove 95 MiB. Source: https://github.com/Scrakk-Team/bamboui/blob/8b8af4297563b22c5161b88a7b2e272ee76aa29d/docs/en/benchmarks/vs/gpui/gpui.md

## 3. Synthetic native GPU A/B

Use existing `target/release/examples/chat_scrolling` if built at the verified current SHA. It is a separate app_id, no real chats/backend, and intentionally not the whole Desktop. Ensure external paths/temporary HOME below do not touch production profiles. An isolated native display must use the same real GPU across trials, rather than Xvfb/software Vulkan. Do not launch a copied production profile or connect to a live backend. If hardware fixture unavailable, leave unmeasured. If a build is required, user can choose a quiet machine; `CARGO_BUILD_JOBS=1 cargo build --locked --release --no-default-features --features jemalloc --example chat_scrolling` (no pins changed). 

Run in one shell *after* the manually verified inventory gate. The variables BIN (absolute release-example path), ICD (one absolute confirmed manifest path), OUT (fresh output dir), SCRIPT (absolute sample_tree.py path) are user-supplied and initialized on the test machine, not exported permanently. Run A/A before A/B, alternate ABBA / BAAB, at least five pairs, one process at a time. For `--fps`, `mixed 2048 1 12 1` is a fixed 400-row synthetic corpus in offscreen 1280×800; identical fonts/locale/theme/scale, driver version, CPU power, compositor and background load. Warm cache, no system cache dropping. For initial-memory questions additionally run the fixture with no args (native window, idle 10s, close manually after sample; verify native surface via compositor). Reuse identical method in A and B; report separate startup cold process vs subsequent idle. `--verify` runs actual native display checks but deliberately disables retained scroll layers. Never compare it to --fps for acceleration.

```sh
# Initialize on test machine BEFORE running: BIN, ICD, OUT, SCRIPT.
: "${BIN:?}" "${ICD:?}" "${OUT:?}" "${SCRIPT:?}"
sha256sum "$BIN" "$ICD" > "$OUT/identity.txt"
run_arm() (
  set -eu
  arm=$1; tag=$2; shift 2
  dest="$OUT/$tag"; mkdir "$dest"
  # New isolated app settings/data per launch; preserve actual display socket location.
  mkdir -p "$dest/home" "$dest/data" "$dest/config" "$dest/cache" "$dest/state"
  export HOME="$dest/home" XDG_DATA_HOME="$dest/data" XDG_CONFIG_HOME="$dest/config"
  export XDG_CACHE_HOME="$dest/cache" XDG_STATE_HOME="$dest/state"
  export PROTEUS_FRAME_STATS=1 PROTEUS_STARTUP_TRACE=1
  case "$arm" in
    A) "$BIN" "$@" >"$dest/stdout.log" 2>"$dest/stderr.log" & ;;
    B) env VK_DRIVER_FILES="$ICD" "$BIN" "$@" >"$dest/stdout.log" 2>"$dest/stderr.log" & ;;
    *) exit 2;;
  esac
  pid=$!
  python3 "$SCRIPT" "$pid" --interval .2 --seconds 120 --maps-once 5 > "$dest/samples.jsonl" &
  sampler=$!
  rc=0; wait "$pid" || rc=$?
  wait "$sampler" || :
  printf '%s\n' "$rc" > "$dest/exit.txt"
  return "$rc"
)
# Baseline variability, then candidate. Keep no concurrent build/run.
run_arm A aa1 --fps mixed 2048 1 12 1
run_arm A aa2 --fps mixed 2048 1 12 1
run_arm A ab1a --fps mixed 2048 1 12 1
run_arm B ab1b --fps mixed 2048 1 12 1
run_arm B ba1b --fps mixed 2048 1 12 1
run_arm A ba1a --fps mixed 2048 1 12 1
# Repeat the paired orders. For native idle separate runs:
# run_arm A idle-a   # close this synthetic fixture window manually after 10–15s
# run_arm B idle-b
# run_arm A verify-a --verify "$OUT/verify-a.json"
# run_arm B verify-b --verify "$OUT/verify-b.json"
```

If display authentication depends on HOME (X11 XAUTHORITY), preserve only the required display authorization mechanism in the isolated test context, not the rest of the production profile; otherwise skip. `--fps` offscreen may use a different adapter path and does not execute product `src/graphics.rs` (example main calls fixture), so this is a renderer/loader probe, not a measurement of product start. The product A/B can be performed by the hardware owner on the same immutable package after creating a separately verified empty/fake-model QA profile with its own backend and settings, never an active session. Compare logs proving product adapter, backend and fallback. No product command is supplied until isolated bootstrap is established.

## 4. Readout and acceptance

- `samples.jsonl`: sampled aggregate PSS, Pss_Anon, Pss_File, RSS, RssFile, swap and per-process name/PID/start identity and CPU ticks (divide tick differences by `hz`, normalized per logical core). CPU should use matched interval deltas for same PID/start, not sum lifetime ticks; short-lived descendants and reparented children may be missed. `missing_pids` and absent fields mean incomplete; absent field != zero. PSS is additive across current process tree; RSS may double count shared pages. PSS_Anon and RssAnon are not interchangeable. No video memory inferred from RSS/PSS. PSS sum sampled sequentially, not atomic. Sampling has observer overhead and misses transient peaks; report sample interval and map scan separately. No native measurements imply no numerical gain claim.
- For matched native idle, compare median of samples from 5–10 seconds after equivalent ready/present event and maximum sampled PSS; separate process tree total vs Desktop. Driver snapshot comes from maps at t=5s since sampler start, so inspect timestamps/actual ready status; if benchmark ends before t=5, run the native idle fixture or adjust one-time snapshot to confirmed same phase. Compare PSS and mapped RSS by driver filename and anonymous totals, not virtual mapping size. CPU excludes sampler. The separate untimed diagnostic can read the full maps once more after readiness. `sample_tree.py` avoids dumping unrelated path names or environment. GPU/VRAM/dedicated shared memory must be measured separately via hardware-appropriate tools; no universal metric assumed.
- For --fps compare `gpu`, `driver`, `backend`, `probe_sha256`, `changed_pixels`, `draws`, `frames`, `composites`, `repaints`, `shaped`, `dirtied`, `input_rebuilds`, update/submit/drain and frame_gap p95/p99. Throughput in the offscreen path is not hardware presentation FPS. For a real displayed scenario use compositor-native presentation feedback (`wp_presentation` or equivalent), only when available with reliable per-window frame mapping, measuring present timestamps and input-to-present p95. `PROTEUS_FRAME_STATS` measures GPUI build/prepaint/paint and reuse/repaint counters, not scene presentation. Product `process.start`, `window.create`, `chat.transcript.render`, `chat.transcript.layout` are source-phase markers, not first real displayed frame. Keep first render/build, submit, compositor presented frame and ready-chat as distinct columns; leave unobserved timing N/A. Do not estimate it from sleep/startup marker.
- A/A variance should be reported first. A/B needs the same physical GPU, surface path and visual/correctness output, no GPU errors or fallback, and reproducible improvement larger than A/A noise with neutral small/normal controls. If Intel direct path or NVIDIA filter already delivers equal PSS/time, record negative result. If restricting a manifest sacrifices portability, fallback, multi-GPU/offload, or causes pixel/feature differences, reject production change. Keep this only as hand-selected diagnostic. Any product proposal requires exact path list and approval, driver capability/PCI gate and untouched fallback.

No vendor edits, no new dependencies, no native claims. This is a test plan, not a product patch.
