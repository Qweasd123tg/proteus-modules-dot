#!/usr/bin/env python3
"""Compile the exact shared fold and compare both previous folds, borrows included."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile

for path in map(Path,sys.argv[1:]):
    helper = re.search(r"^pub\(super\) fn catalog_suffix\(.*?^\}",path.read_text(),re.M|re.S)[0]
    source = "mod source {\n" + helper + "\n}\n" + r"""
use std::borrow::Cow;

fn check(suffix: &str) {
    let previous_language = suffix
        .bytes()
        .any(|byte| !byte.is_ascii() || byte.is_ascii_uppercase())
        .then(|| suffix.to_lowercase());
    let previous_icon;
    let previous_icon = if suffix.bytes().all(|b| b.is_ascii() && !b.is_ascii_uppercase()) {
        suffix
    } else {
        previous_icon = suffix.to_lowercase();
        &previous_icon
    };
    let actual = source::catalog_suffix(suffix);
    assert_eq!(actual.as_ref(), previous_language.as_deref().unwrap_or(suffix));
    assert_eq!(actual.as_ref(), previous_icon);
    assert_eq!(matches!(actual, Cow::Borrowed(_)), previous_language.is_none());
    if let Cow::Borrowed(bytes) = actual {
        assert!(std::ptr::eq(bytes, suffix));
    }
}

fn main() {
    let mut n=0;
    for scalar in (0..=0x10_FFFF).filter_map(char::from_u32) {
        let mut bytes=[0;4];
        check(scalar.encode_utf8(&mut bytes));
        n+=1;
    }
    assert_eq!(n, 1_112_064);
    let phrases=["","ascii-2_", "RS", "marKdown", "ＭＤ", "ΣΣ", "AΣ\u{0301}Σ",
                 "Ι\u{0307}", "Text😃", "Cc::!\u{0000}","héLlO", "abc123!?_"];
    for phrase in phrases {
        check(phrase);
    }
    println!("{n} scalars, {} phrases; same bytes and ownership",phrases.len());
}
"""
    with tempfile.TemporaryDirectory(prefix="files-suffix-") as directory:
        src=Path(directory)/"suffix.rs"
        exe=Path(directory)/"suffix"
        src.write_text(source)
        subprocess.run(["rustc","--edition","2024","-O",str(src),"-o",str(exe)],check=True)
        print(path.name, subprocess.check_output([exe],text=True).strip())
