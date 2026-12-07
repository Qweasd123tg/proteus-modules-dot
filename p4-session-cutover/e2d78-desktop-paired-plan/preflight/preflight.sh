#!/usr/bin/env bash
# Local inspection only: no checkout, package install, cargo, renderer, or data writes.
set -eu
test "$#" = 2 || { echo "usage: preflight.sh /path/to/checkout expected-git-tree" >&2; exit 2; }
export GIT_OPTIONAL_LOCKS=0 GIT_NO_LAZY_FETCH=1
repo=$1
expected=$2
[[ $expected =~ ^[0-9a-f]{40}$ ]] || exit 2
cd -- "$repo"
test "$(git rev-parse --show-toplevel)" = "$PWD"
actual=$(git rev-parse 'HEAD^{tree}')
status=0
printf 'commit=%s\ntree=%s\nexpected=%s\n' "$(git rev-parse HEAD)" "$actual" "$expected"
if [[ $actual != "$expected" ]] || ! git diff --no-ext-diff --no-textconv --quiet HEAD --; then
  echo "STOP: commit tree differs or tracked files changed"
  status=1
fi
if [[ -n $(git ls-files --others --exclude-standard) ]]; then
  echo "STOP: untracked paths (not printed); use a dedicated pilot checkout"
  status=1
fi
for f in Cargo.lock Cargo.toml rust-toolchain.toml vendor/gpui-fast/Cargo.toml +  vendor/gpui-fast-linux/Cargo.toml vendor/gpui-fast-wgpu/Cargo.toml +  vendor/gpui-component/Cargo.toml vendor/gpui-base/Cargo.toml vendor/gpui-kit/Cargo.toml; do
  if [[ ! -f $f ]]; then printf 'missing=%s\n' "$f"; status=1; fi
done
if [[ -f Cargo.lock ]]; then sha256sum Cargo.lock; fi
if [[ -f rust-toolchain.toml ]]; then
  pin=$(sed -n 's/^channel[[:space:]]*=[[:space:]]*"\([^"]*\)".*$/\1/p' rust-toolchain.toml)
  printf 'rust_pin=%s\n' "$pin"
  if command -v rustup >/dev/null; then
    if ! rustup toolchain list | awk -v pin="$pin" '$1==pin || index($1,pin "-")==1 {found=1} END{exit !found}'; then
      echo "pinned toolchain not listed by rustup (check separately if externally installed)"
      status=1
    fi
  else
    echo 'rustup not available; verify external rustc against the reported pin'
  fi
fi
if command -v pkg-config >/dev/null; then
  for p in xcb xkbcommon xkbcommon-x11 fontconfig freetype2; do
    if ! pkg-config --exists "$p"; then printf 'missing_pkg_config=%s\n' "$p"; status=1; fi
  done
else
  echo "pkg-config not available"; status=1
fi
show_fs() {
  local p=$1
  while [[ ! -e $p ]]; do p=$(dirname -- "$p"); done
  df -hP -- "$p"
}
show_fs "$PWD"
show_fs "${CARGO_TARGET_DIR:-$PWD/target}"
show_fs "${CARGO_HOME:-$HOME/.cargo}"
show_fs "${TMPDIR:-/tmp}"
wayland=
if [[ -n ${WAYLAND_DISPLAY:-} && -n ${XDG_RUNTIME_DIR:-} ]]; then
  case "$WAYLAND_DISPLAY" in /*) wayland=$WAYLAND_DISPLAY;; *) wayland=$XDG_RUNTIME_DIR/$WAYLAND_DISPLAY;; esac
fi
if [[ -n $wayland && -S $wayland ]]; then
  echo "Wayland socket found (not a rendering test)"
elif [[ -n ${DISPLAY:-} ]]; then
  echo "X11 DISPLAY set (not an auth or rendering test)"
else
  echo "no advertised local Wayland socket or X11 DISPLAY"; status=1
fi
printf 'zig_cmd=%s\n' "$(command -v zig || :)"
test ! -d build/tools || printf 'desktop_build_tools_cache=present_unverified\n'
if [[ -d /dev/dri ]]; then printf 'dri=present_unverified\n'; fi
printf 'preflight_exit=%s (not a build, Portable, or native run)\n' "$status"
exit "$status"
