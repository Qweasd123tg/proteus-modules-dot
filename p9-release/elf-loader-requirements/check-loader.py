#!/usr/bin/env python3
"""Read ELF loader metadata for three exact development artifacts. Never run them."""
import argparse
import hashlib
import json
import os
import re
import stat
import subprocess
import sys

INTERP = "/lib64/ld-linux-x86-64.so.2"
COMMON = ["libgcc_s.so.1", "libm.so.6", "libc.so.6", "ld-linux-x86-64.so.2"]
PINS = {
    "core": (
        "ffa487ec763dea94d6c85404d5e4c4eaa527beb3d4a1b3a1370d1fe9174d9d52",
        "8803de3eb6519add43a50ed179572e9148a23c66", "2.39", COMMON,
        "CLI dev ELF from Core tree b657aa95ab8ef9e92f8a7f65aa19925a17960733",
    ),
    "storage": (
        "9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06",
        "126e9f83ae14b87310f33b169454ee9991d3e2ca", "2.34", COMMON,
        "Session storage dev ELF from Modules tree 43cb54a16c1235235746fcfd50d53aa9f24cce72",
    ),
    "markdown": (
        "ea023b2c4cc2c66d6d9b0a35b68e0869da5eac8a2fa6c7c014f7d9415061f606",
        "024b074ebde09dbf3255a10824d2b099be623980", "2.34",
        ["libgcc_s.so.1", "libc.so.6", "ld-linux-x86-64.so.2"],
        "Known dev renderer staged by Extensions f810494c64b658333c33f3bcc50181e1c7ec3a16 into the installed layout",
    ),
}


def require(test, message):
    if not test:
        raise ValueError(message)


def ver(version):
    return tuple(map(int, version.split(".")))


def parse_versions(report):
    """Parse VERNEED, distinct from each undefined symbol's binding in DYNSYM."""
    provider = None
    needs = []
    text = report.split("Version needs section ", maxsplit=1)
    require(len(text) == 2, "missing GNU version-needs section")
    for line in text[1].splitlines():
        if m := re.search(r"\bFile:\s+(\S+)\s+Cnt:\s+\d+\s*$", line):
            provider = m[1]
        if m := re.search(
            r"\bName:\s+(GLIBC_\S+)\s+Flags:\s+(.*?)\s+Version:\s+(\d+)\s*$", line,
        ):
            require(provider, "version node has no provider")
            needs.append({"name": m[1], "provider": provider, "flags": m[2], "index": int(m[3])})
    numbered = [item for item in needs if re.fullmatch(r"GLIBC_\d+(?:\.\d+)+", item["name"])]
    unflagged = [item for item in numbered if "weak" not in item["flags"].lower().split()]
    require(unflagged, "missing non-weak numeric GLIBC version requirements")
    floor = max((item["name"][6:] for item in unflagged), key=ver)
    imports = []
    for bind, symbol, version in re.findall(
        r"^\s*\d+:\s+\S+\s+\d+\s+\S+\s+(\S+)\s+\S+\s+UND\s+(\S+)@(GLIBC_\S+)\s+\(\d+\)\s*$",
        report, flags=re.M,
    ):
        if version == f"GLIBC_{floor}":
            imports.append({"binding": bind, "symbol": symbol})
    require(imports, "no undefined imports at expected version floor")
    return floor, needs, sorted(imports, key=lambda item: item["symbol"])


def describe(role, path, readelf):
    expected_sha, expected_bid, expected_floor, expected_deps, provenance = PINS[role]
    with open(path, "rb") as stream:
        identity = os.fstat(stream.fileno())
        require(stat.S_ISREG(identity.st_mode), "expected a regular ELF file")
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
        require(digest == expected_sha, f"SHA-256 mismatch: got {digest}; expected {expected_sha}")
        report = subprocess.run(
            [readelf, "-W", "-h", "-l", "-d", "-n", "-V", "--dyn-syms",
             f"/proc/self/fd/{stream.fileno()}"],
            pass_fds=(stream.fileno(),), env={**os.environ, "LC_ALL": "C"},
            text=True, encoding="utf-8", capture_output=True, check=True,
        )
        require(not report.stderr.strip(), "readelf emitted diagnostics")
        require(identity.st_mtime_ns == os.fstat(stream.fileno()).st_mtime_ns,
                "input changed while reading")
    data = report.stdout
    fields = {key: re.findall(rf"^\s*{key}:\s*(\S[^\n]*)$", data, flags=re.M)
              for key in ("Class", "Machine", "Data")}
    require(fields == {"Class": ["ELF64"], "Machine": ["Advanced Micro Devices X86-64"],
                       "Data": ["2's complement, little endian"]}, "unexpected ELF architecture")
    interpreters = re.findall(r"\[Requesting program interpreter: ([^\]]+)\]", data)
    require(interpreters == [INTERP], "unexpected PT_INTERP")
    needed = re.findall(r"\(NEEDED\)\s+Shared library: \[([^\]]+)\]", data)
    tags = re.findall(r"^\s*0x[0-9a-f]+\s+\((\S+)\)", data, flags=re.M)
    require(needed == expected_deps, "unexpected DT_NEEDED")
    require(not ({"RPATH", "RUNPATH"} & set(tags)), "unexpected DT_RPATH/DT_RUNPATH")
    build_ids = re.findall(r"\bBuild ID:\s*([0-9a-f]+)", data)
    require(build_ids == [expected_bid], "unexpected or missing GNU build ID")
    floor, requirements, imports = parse_versions(data)
    require(floor == expected_floor, f"unexpected direct GLIBC node floor: {floor}")
    return {"source_provenance": provenance, "sha256": digest, "bytes": identity.st_size,
            "gnu_build_id": expected_bid, "elf_class": "ELF64", "machine": "x86_64",
            "byte_order": "little", "pt_interp": INTERP, "dt_needed": needed,
            "dt_rpath": None, "dt_runpath": None, "glibc_version_needs": requirements,
            "glibc_direct_nonweak_node_floor": floor, "imports_at_floor": imports}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for role in PINS:
        parser.add_argument(f"--{role}", required=True, help=f"path to the pinned {role} ELF")
    parser.add_argument("--readelf", default="readelf", help="GNU readelf command")
    args = parser.parse_args()
    artifacts = {}
    for role in PINS:
        try:
            artifacts[role] = describe(role, getattr(args, role), args.readelf)
        except (ValueError, OSError, subprocess.CalledProcessError) as error:
            print(f"{role}: {error}", file=sys.stderr)
            return 1
    print(json.dumps({
        "schema_version": 1, "status": "exact_static_metadata_matches",
        "runtime_certified": False, "release_built": False, "artifacts": artifacts,
        "max_direct_nonweak_glibc_node_across_inputs": max(
            (item["glibc_direct_nonweak_node_floor"] for item in artifacts.values()), key=ver),
    }, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
