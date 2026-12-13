"""Stage isolated external TUI test inputs from a source tree. Never edit the source."""
from pathlib import Path
import hashlib, sys
here=Path(__file__).resolve().parent
def stage(side, source, out, count):
    assert side in ('before','after')
    pos=int(side=='after')
    assert not out.exists(), 'target directory must be new'
    content={}
    for line in (here/'sources.txt').read_text().splitlines():
        parts=line.split()
        rel=parts[2]
        assert rel.startswith('crates/proteus-tui/') and '..' not in Path(rel).parts
        data=(source/rel).read_bytes()
        assert hashlib.sha256(data).hexdigest()==parts[pos], rel
        content[rel]=data
    assert len(content)==19
    out.mkdir()
    for rel,data in content.items():
        dst=out/rel
        dst.parent.mkdir(parents=True,exist_ok=True)
        if rel.endswith('/conversation.rs'):
            if count:
                # Optional separate probe: once, immediately after the resident slice copy.
                pivot=['.extend_from_slice(&source.rows[..window.end.saturating_sub(base)]);',
                       'let rows = source.rows[window.resident(base)].to_vec();'][pos].encode()
                expr=[b'rows.rows.len()',b'rows.len()'][pos]
                assert data.count(pivot)==1
                data=data.replace(pivot,pivot+b'\n            eprintln!("COPIED {} {} {} {} {}",window.total,base,window.start,window.end,'+expr+b');')
            data+=b'\n'+(here/'window_test.rs').read_bytes()
        if rel.endswith('/children.rs'):
            data+=b'\n'+(here/'dump.rs').read_bytes()
        dst.write_bytes(data)
        print(hashlib.sha256(data).hexdigest(),rel)
if __name__=='__main__':
    assert len(sys.argv)==4 or (len(sys.argv)==5 and sys.argv[4]=='--count')
    stage(sys.argv[1],Path(sys.argv[2]),Path(sys.argv[3]),len(sys.argv)==5)
