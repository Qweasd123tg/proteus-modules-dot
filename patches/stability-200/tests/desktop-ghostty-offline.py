#!/usr/bin/env python3
"""Compare Ghostty prepare in production before/after, Python URL call intercepted.

Pass BEFORE_SCRIPTS AFTER_SCRIPTS SUPPORT_SCRIPTS containing actual Desktop
toolchain sources. SUPPORT_SCRIPTS resolves untouched helper modules. Zig is
an ordinary local executable stand-in; the cache uses real tar file I/O.
"""
import os, pathlib, subprocess, sys, tarfile, tempfile, io, urllib.request
from unittest.mock import patch
before, after, helpers = [pathlib.Path(p).resolve() for p in sys.argv[1:4]]
term=(before/"terminal_toolchain.py").read_text(encoding="utf-8")
desk=(before/"desktop_toolchain.py").read_text(encoding="utf-8")
new_term=(after/"terminal_toolchain.py").read_text(encoding="utf-8")
new_desk=(after/"desktop_toolchain.py").read_text(encoding="utf-8")
class NetworkProbe(Exception): pass
with tempfile.TemporaryDirectory(prefix="proteus-w37-offline-ghostty-") as tmp:
    root=pathlib.Path(tmp)
    sys.path.insert(0,str(root))
    sys.path.insert(1,str(helpers))
    for label,term_src,desk_src in (("baseline",term,desk),("candidate",new_term,new_desk)):
        folder=root/label
        folder.mkdir()
        (root/"terminal_toolchain.py").write_text(term_src)
        (root/"desktop_toolchain.py").write_text(desk_src)
        sys.modules.pop("terminal_toolchain",None)
        sys.modules.pop("desktop_toolchain",None)
        import desktop_toolchain
        import terminal_toolchain
        expected="fixture.cache"
        expected_url="https://example.invalid/local-fixture-only"
        terminal_toolchain.PACKAGES=[("fixture",expected_url,expected)]
        manifest='[features]\ndefault = ["ghostty-vt"]\nghostty-vt = []\n'
        live=folder/"explicit-zig"
        cache=folder/"cache"
        cached_package=cache/"p"/(expected+".tar.gz")
        cached_package.parent.mkdir(parents=True)
        cached_package.write_bytes(b"local fixture only")
        live.write_text(
            f"#!{sys.executable}\nimport sys\n"
            f"if sys.argv[1] == 'version': print({terminal_toolchain.ZIG_VERSION!r})\n"
            f"if sys.argv[1] == 'env': print('.global_cache_dir = '+{__import__('json').dumps(str(cache))!r})\n"
            f"if sys.argv[1] == 'fetch': print({expected!r})\n"
        )
        live.chmod(0o755)
        def witness(url,*args,**kw):
            raise NetworkProbe(url)
        for mode,flags,environment in (
            ("cold-zig-env",[],{"PATH":"","CARGO_NET_OFFLINE":"true"}),
            ("cold-dep-env",[],{"ZIG":str(live),"CARGO_NET_OFFLINE":"true"}),
            ("cold-flag-offline",["--offline"],{"ZIG":str(live),"CARGO_NET_OFFLINE":"false"}),
            ("cold-flag-frozen",["--frozen"],{"ZIG":str(live)}),
            ("ordinary-online-default",[],{"ZIG":str(live)}),
            ("offline-after-libtest-delimiter",["--","--offline"],{"ZIG":str(live)}),
        ):
            check=folder/mode
            check.mkdir()
            (check/"Cargo.toml").write_text(manifest)
            with patch.object(urllib.request,"urlopen",side_effect=witness) as probe:
                try:
                    desktop_toolchain.prepare_desktop(check,flags,environment)
                except NetworkProbe:
                    assert label=="baseline" or mode in ("ordinary-online-default","offline-after-libtest-delimiter"),(label,mode)
                    assert probe.call_count==1
                except RuntimeError as err:
                    assert label=="candidate" and mode.startswith("cold-"),(label,mode,err)
                    assert "Offline Ghostty toolchain cache is missing" in str(err),err
                    assert probe.call_count==0
                else:
                    raise AssertionError((label,mode))
        # Seed the actual raw tar.gz path named by production's pinned package
        # metadata, then exercise real download cache reuse, flattening, Zig
        # stub and receipt publication without allowing Python to contact network.
        # Determine the missing filename without touching the download.
        if label=="candidate":
            cached_root=folder/"warm"
            cached_root.mkdir()
            (cached_root/"Cargo.toml").write_text(manifest)
            with patch.object(urllib.request,"urlopen",side_effect=witness):
                try:
                    desktop_toolchain.prepare_desktop(cached_root,["--offline"],{"ZIG":str(live)})
                except RuntimeError as err:
                    raw_prefix="Offline Ghostty toolchain cache is missing "
                    archive=pathlib.Path(str(err).removeprefix(raw_prefix).removesuffix("; prepare it once online"))
                else:
                    raise AssertionError("missing dependency not detected")
                archive.parent.mkdir(parents=True)
                with tarfile.open(archive,"w:gz") as target:
                    member=tarfile.TarInfo("upstream/package.txt")
                    item=b"test"
                    member.size=len(item)
                    target.addfile(member,io.BytesIO(item))
                first=desktop_toolchain.prepare_desktop(cached_root,["--offline"],{"ZIG":str(live)})
                second=desktop_toolchain.prepare_desktop(cached_root,["--offline"],{"ZIG":str(live)})
                assert first==second and first["CARGO_NET_OFFLINE"]=="true" and first["ZIG"]==str(live)
                assert (cached_root/"build/tools/ghostty-toolchain.json").is_file()
        print(f"{label}: matched six cold/env/flag probes" + (" and warm cache replay" if label=="candidate" else ""))
