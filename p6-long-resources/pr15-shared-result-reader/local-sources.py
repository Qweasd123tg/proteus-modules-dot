import re
import sys
import tomllib
from pathlib import Path

work, core = (Path(arg).resolve() for arg in sys.argv[1:3])
want = {
    "proteus-session-semantics", "proteus-module-sdk", "proteus-contracts",
    "proteus-module-protocol", "proteus-process-host", "proteus-core",
}
pin_url = "https://github.com/Proteus-harness/Proteus-core.git"
pin = "b657bfd7cbf9f11ad3853893392ffa1afe95f492"
manifest, lock = work / "Cargo.toml", work / "Cargo.lock"
m0, l0 = manifest.read_text(), lock.read_text()
src = re.compile(r'^(proteus-[\w-]+) = \{ git = "'+re.escape(pin_url)+r'", rev = "'+pin+r'"(, default-features = false)? \}$', re.M)
found = set()
def rewrite(match):
    name, flags = match.groups()
    assert name in want
    assert (core / "crates" / name / "Cargo.toml").is_file(), name
    found.add(name)
    return f'{name} = {{ path = "{core}/crates/{name}"{flags or ""} }}'
m1 = src.sub(rewrite, m0)
assert found == want, found
old_src = "git+" + pin_url + "?rev=" + pin + "#" + pin
l1, count = re.subn('^source = "' + re.escape(old_src) + r'"\n', "", l0, flags=re.M)
assert count == len(want), count
before, after = (tomllib.loads(x)["package"] for x in (l0, l1))
changed = set()
assert len(before) == len(after)
for x, y in zip(before, after):
    if x != y:
        assert x.get("source") == old_src and x["name"] in want
        assert {k:v for k,v in x.items() if k != "source"} == y
        changed.add(x["name"])
assert changed == want
manifest.write_text(m1)
lock.write_text(l1)
print("Versions, checksums and dependency edges unchanged; six pinned sources became local.")
