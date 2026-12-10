from pathlib import Path
import sys

stock, optimized = [Path(path).read_text() for path in sys.argv[1:]]
for name, source in [("old", stock), ("new", optimized)]:
    types = source[source.index("#[derive(Serialize)]\n", source.index("pub(crate) struct CommitSummary")):source.index("pub(super) fn head_commit")]
    parser = source[source.index("/// Local branches,"):].split("\n#[cfg(test)]", 1)[0]
    time = source[source.index("pub(super) fn parse_commit_time"):source.index("#[derive(Serialize)]")]
    output = "Ok(serde_json::to_vec(&branches(Path::new(\".\"))?)?.into())" if name == "old" else 'branches_json(Path::new("."))'
    Path(f"{name}.rs").write_text(f"use super::*;\n{types}\n{time}\n{parser}\npub fn replay() -> Result<Bytes> {{ {output} }}\n")
