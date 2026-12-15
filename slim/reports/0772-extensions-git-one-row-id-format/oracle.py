#!/usr/bin/env python3
"""Build only FileRow's actual definition plus neutral enum stubs. Usage: oracle.py model.rs."""
from pathlib import Path
import subprocess,sys,tempfile
src=Path(sys.argv[1]).read_text()
enum=src[src.index("#[derive(Clone, Copy, Debug, Eq, PartialEq)]\npub(super) enum FileRow"):
         src.index("/// How much of a file is in the index.")]
enum=enum.replace("pub(super) ","")
test=r'''
enum Section { Staged, Unstaged }
enum Staging { Staged, Unstaged }
fn main() {
    let prefixes=["","file","staged","unstaged","x","FIG","FILE","staged ","file\0","🦀","staged:repeat",
        "file:unstaged","unstaged:file","file/file","unstaged/staged","section","branch","папка","❌"];
    let tails=["","a","a:b",":",":slow","already/staged","file:","file:foo.rs","🦀:лампа",".hidden",".",
        "Îd:セクション", "набросок.rs", "foo.txt\0", "a\nb.rs","tail ", " begins", "a/b/","a//b","status:ignored"];
    let kinds=[(FileRow::File,"file"),(FileRow::Staged,"staged"),(FileRow::Unstaged,"unstaged")];
    assert!(FileRow::in_section(Section::Staged)==FileRow::Staged);
    assert!(FileRow::in_section(Section::Unstaged)==FileRow::Unstaged);
    assert!(matches!(FileRow::Staged.staging(|| panic!()), Staging::Staged));
    assert!(matches!(FileRow::Unstaged.staging(|| panic!()), Staging::Unstaged));
    assert!(matches!(FileRow::File.staging(|| Staging::Staged), Staging::Staged));
    let mut checked=0;
    for a in prefixes { for b in tails { for c in tails {
        for input in [a.to_owned(), b.to_owned(), format!("{a}:{b}"), format!("{a}:{b}:{c}")] {
            let expected=kinds.iter().find_map(|&(k,key)| {
                input.strip_prefix(&format!("{key}:")).map(|tail|(k,tail))
            }).unwrap_or((FileRow::File,&input));
            let actual=FileRow::parse(&input);
            assert_eq!(actual,expected,"{input:?}");
            assert_eq!(actual.1.as_ptr(),expected.1.as_ptr(),"return the path from its original input");
            checked+=1;
        }
        let tail=format!("{b}:{c}");
        for (kind,key) in kinds {
            let id=kind.id(&tail);
            assert_eq!(id,format!("{key}:{tail}"));
            assert_eq!(FileRow::parse(&id),(kind,tail.as_str()));
            checked+=1;
        }
    }}}
    println!("{checked} successful cases");
}
'''
with tempfile.TemporaryDirectory(prefix="row-codec-") as tmp:
    path=Path(tmp)/"picker.rs"; exe=Path(tmp)/"picker"
    path.write_text(enum+test)
    subprocess.run(["rustc","--edition","2024", "-C","debuginfo=0", str(path),"-o",str(exe)],
                   check=True,capture_output=True)
    subprocess.run([str(exe)],check=True)
