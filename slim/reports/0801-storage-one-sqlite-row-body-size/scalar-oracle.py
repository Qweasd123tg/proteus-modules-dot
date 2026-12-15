from pathlib import Path
import re,sys

def take(p,expr):
    out=re.findall(expr,p.read_text(),re.M|re.S)
    assert len(out)==1,(str(p),len(out))
    return out[0]
def main(old,new):
    p=Path('storage/record-store/src/sqlite_conversation')
    old,new=Path(old),Path(new)
    bas=old/p/'canonical.rs'; mod=old/p.with_suffix('.rs'); after=new/p/'canonical.rs'
    bounded=take(bas,r'(?m)^[ ]*ensure!\(\n[ ]*bytes > HEADER && bytes - HEADER <= MAX_BODY,\n[ ]*"invalid canonical Conversation record size"\n[ ]*\);')
    decoded=take(bas,r'(?m)^[ ]*ensure!\(\n[ ]*payload\.len\(\) > HEADER && payload\.len\(\) - HEADER <= MAX_BODY,\n[ ]*"invalid canonical Conversation record size"\n[ ]*\);')
    body=take(after,r'^fn canonical_body_len\(payload_len: usize\) -> Result<usize> \{.*?^\}')
    assert take(mod,r'^const HEADER: usize = [^\n;]+;')==take(new/p.with_suffix('.rs'),r'^const HEADER: usize = [^\n;]+;')
    assert take(mod,r'^const MAX_BODY: usize = [^\n;]+;')==take(new/p.with_suffix('.rs'),r'^const MAX_BODY: usize = [^\n;]+;')
    print('use anyhow::{Context, Result, ensure};')
    print(take(mod,r'^const HEADER: usize = [^\n;]+;'))
    print(take(mod,r'^const MAX_BODY: usize = [^\n;]+;'))
    print("fn old_bounded(bytes: usize) -> Result<usize> {"+bounded+" Ok(bytes - HEADER) }")
    print("fn old_decode(bytes: usize) -> Result<usize> {"+decoded.replace('payload.len()', 'bytes')+" Ok(bytes - HEADER) }")
    print(body)
    print('''
fn main() {
    let mut sizes = vec![usize::MAX, usize::MAX - HEADER, usize::MAX / 2];
    sizes.extend(0..=1024);
    sizes.extend((MAX_BODY + HEADER - 512)..=(MAX_BODY + HEADER + 512));
    sizes.extend([HEADER + 1, HEADER + 2, HEADER + 63, HEADER + 64, HEADER + 65,
                  HEADER + (1 << 18), HEADER + (1 << 19), HEADER + (1 << 25)]);
    sizes.sort_unstable();
    sizes.dedup();
    let mut passes = 0;
    let mut refusals = 0;
    let mut comparisons = 0;
    for size in sizes {
        let result = canonical_body_len(size).map_err(|err| err.to_string());
        for original in [old_bounded(size), old_decode(size)] {
            assert_eq!(result, original.map_err(|err| err.to_string()), "total bytes: {size}");
            if result.is_ok() { passes += 1; } else { refusals += 1; }
            comparisons += 1;
        }
    }
    println!("header={HEADER} max={MAX_BODY} comparisons={comparisons} passes={passes} refusals={refusals}");
}
''')

main(*sys.argv[1:])
