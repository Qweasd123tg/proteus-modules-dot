from pathlib import Path
import sys

for name, source in zip(("old", "new"), sys.argv[1:], strict=True):
    content = Path(source).read_text()
    path_predicate = content[content.index("pub(crate) fn is_config_file_path"):content.index("pub(crate) fn single_config_file_for_warning")]
    warning_and_listing = content[content.index("pub(crate) fn mixed_config_files_warning"):].split("\n#[cfg(test)]", 1)[0]
    # At the exact predicate call site, count metadata requests, then still use
    # the original std function. This is not kernel syscall tracing.
    assert warning_and_listing.count("path.is_file()") == 1
    warning_and_listing = warning_and_listing.replace(
        "path.is_file()", "super::metadata_is_file(path)", 1
    )
    prelude = "use std::{fs, path::{Path, PathBuf}};\n" + ("use std::fmt::Write as _;\n" if name == "new" else "")
    Path(f"{name}.rs").write_text(prelude + 'const INIT_CONFIG_FILE: &str = "config.toml";\n' + path_predicate + warning_and_listing)
