# TUI: restore the V1 migration test inputs (unapplied fixup)

Source and provenance audit only. No asset imported or test run here. Not a numbered product change.

## Scope

At `b7cc2a1bac9ca7bf7f1a21b09c254a72752a9a89` and the prior-100 stack `e3ab261ffdb4189ed1e86affab485bcac40e4c7c` (paths still unchanged through #0202), `packages/cli-rs/crates/ui/tests/all/theme_oracle.rs:7,141,192` expects the old `packages/tui/src/theme/assets` tree. Neither tree contains it. The normal migration test skips unreadable files and checks that it saw at least one; Mini unwraps each non-system read. No Cargo result inferred.

Desktop `scripts/release.py::tui_gate` selects `--lib --bins`. The TUI README also selects `--lib` for opencode-ui, not its integration target. `.cargo/config.toml`, Desktop `scripts/portable_tui.py` and TUI `script/opentui_native.py` prepare OpenTUI native binaries, headers and notices, not theme sources. No TUI CI workflow or generator supplies them in these snapshots.

## Inputs and attribution

[OpenCode 2.5.1, exact source tree](https://github.com/anomalyco/opencode/tree/d98c6c183c72d0f9aa66108721b2a27c04936df2/packages/tui/src/theme/assets) has 33 V1 JSON files plus `v2/`. Use the 32 files below only; `opencode.json` is an unused V1 copy. Both `opencode` and `opencode-classic` are V2 in the default catalog. Keep the original [MIT license](https://github.com/anomalyco/opencode/blob/d98c6c183c72d0f9aa66108721b2a27c04936df2/LICENSE), **Copyright (c) 2025 opencode**, in full. Its blob at both roots is identical; no nested license or notice file on the source path. Preserve any notices in the JSON bytes.

Pinned Git blob IDs. `tokyonight.json` already matches. Missing: 31 files, 143,487 bytes.

```text
ebd829f4efedc5cfe096e21c7914894779ee500b aura.json
92957ac850cc57c6d68643f5bff3d7cd6facdee1 ayu.json
a9b7dc46aa46620d69825a6ed4629f4e6445d9c6 carbonfox.json
b5fdc9ac5b519663f56f02feffcf475a422ce44e catppuccin-frappe.json
363faa626969b19668929f48caa443f1510b2203 catppuccin-macchiato.json
4f00bad1e2f1d110cf831796b9f630f40b2749d8 catppuccin.json
509ae086dfc82d00ee1ba66c7887d1a30dcd5112 cobalt2.json
39c37112b773ded55b2a27f8846d642f6da1fa8a cursor.json
0e493194a512939e6912bc94d8cc19128810ef57 dracula.json
29924b5e31b95a672eaa3a94bc21f755a549b7f7 everforest.json
c8cc0744d773c73c66d25cd20c270a4c6063f8b9 flexoki.json
1136c818b0fa77230ce0e8a8310aff27dba620c9 github.json
50c835752ae97b6e2f981ecd739c8de80230bccc gruvbox.json
0efe548d6f41220690466e9879c33373d95bc3f8 kanagawa.json
c1b814cf7eebc1139dd0d7365c4ac15e14eceb83 lucent-orng.json
c9e694b2f93d40350be02c2c7e5a4d3ab8d21be7 material.json
a9cb3a77dee69436e93e174e2160d3ab5e8f5715 matrix.json
dfd4f35298e7f18d015e87031a7c3364fae92a3d mercury.json
7cc1066c1b817a81cd4b7931a5010baaf2b11b0f monokai.json
d123396de37a9de5de6dbf4c878582fac5f85de9 nightowl.json
a235cfe4d9eab41d765e000dc3e463991c8c9473 nord.json
9776f3b1b80f1b8f0327ff4179e33c0f9cbda6b4 one-dark.json
5811da06e5471499af0d209805afb31671d833cf orng.json
5c39d927faacac8fb713098f2cb11e7029209e88 osaka-jade.json
803ac7c23c77d93c553ec47c3a24a7dbddff1a63 palenight.json
7e1db3760a9edd24343974776afe37fdd155f3ac rosepine.json
ddf5d3ae86d9b14df986181155b40c7f47a696ef solarized.json
6ed47fe0b6dca52e5834d1fd1f0b08b926cc5e91 synthwave84.json
a69d4b985e01c397d88b9545117164e4d9c6c3db tokyonight.json
119e562114755cf211e93253abd6256c620116eb vercel.json
2f1135878cbcca7de559f6386a0454654e7c5f10 vesper.json
9407d2b19b5d92f5f6a8c05334d1a40ee26a6774 zenburn.json
```

## Reproduction in a fresh disposable TUI checkout

Set `OC` to a local OpenCode Git checkout containing the pin; set `DOC` to this Markdown file. At the TUI root, verify before copying. This creates missing files only.

```sh
python3 -B - "$OC" "$DOC" <<'PY'
from pathlib import Path
import hashlib, re, subprocess, sys
if not __debug__: raise RuntimeError('checks required')
pin = "d98c6c183c72d0f9aa66108721b2a27c04936df2"
src = "packages/tui/src/theme/assets"
dst = Path("packages/cli-rs/assets/theme")
def git(*args):
    return subprocess.check_output(["git", "-C", sys.argv[1], *args])
def blob(raw):
    return hashlib.sha1(b"blob %d\0" % len(raw) + raw).hexdigest()
assert git("rev-parse", pin+":"+src).strip() == b"584a167f6d877a1293386849a678edf2575ab5f4"
for rel, sha in [
    ("LICENSE", "6439474beed8e0271df9862eff97ffd70ec2464c"),
    ("packages/cli-rs/crates/ui/tests/all/theme_oracle.rs", "1ac32714100fb5ab6c29fdb933aff351dc1d501f"),
    ("packages/cli-rs/parity/fixtures/U.1/tokens.json", "829910dd3341f35d8eaa216e5b0a2bce767f4840"),
]:
    assert blob(Path(rel).read_bytes()) == sha == git("rev-parse", pin+":"+rel).decode().strip()
rows = re.findall(r"^([0-9a-f]{40}) ([a-z0-9-]+\.json)$", Path(sys.argv[2]).read_text(), re.M)
assert len(rows) == 32 and dst.is_dir()
assert {n for _,n in rows} == set(git("ls-tree","--name-only",pin+":"+src).decode().split()) - {"opencode.json","v2"}
todo = []
for sha, name in rows:
    file = dst / name
    raw = git("cat-file", "blob", pin+":"+src+"/"+name)
    assert blob(raw) == sha and not file.is_symlink()
    if file.exists():
        assert file.read_bytes() == raw
    else:
        todo.append((file, raw))
for file, raw in todo:
    with file.open("xb") as out:
        out.write(raw)
    assert file.read_bytes() == raw
PY
```

In `theme_oracle.rs`, change only the `ASSETS` suffix to `/../../assets/theme`, skip only the two V2 names for the default migration and require every other raw read. Keep Mini, system, built-in and error checks intact. Expect **59 raw V1 cases per migration**, in addition to the 63 default and 71 Mini catalog entries including 12 Mini system cases. Never regenerate expected tokens from the candidate. With native prerequisites prepared per the TUI README:

```sh
cd packages/cli-rs
cargo test --locked -p opencode-ui --test all theme_oracle::
```

Confirm the test summary is nonempty and includes both migration tests. Recheck the staged asset blob IDs before committing, preserving bytes across platforms.
