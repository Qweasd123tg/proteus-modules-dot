from pathlib import Path
out = []
for name, side, part in [('before','A','String'), ('after','B','SharedString')]:
    l=(Path(side)/'src/ui/extensions/declarative/list.rs').read_text()
    a=l.index('        let additional = ')
    b=l.index('        v_flex()', l.index('        let detail = ',a))
    t=(Path(side)/'src/ui/extensions/declarative/tree_row.rs').read_text()
    c=t.index('        let hint = ')
    d=t.index('        let selected = ',c)
    out.append(f'''
mod {name} {{
    use super::*;
    pub(crate) fn list(row: &Row) -> (Option<{part}>, Option<{part}>) {{
{l[a:b]}        (hint, detail)
    }}
    pub(crate) fn tree(row: &Row) -> Option<SharedString> {{
{t[c:d]}        hint.map(SharedString::from)
    }}
}}
''')
Path('exact.rs').write_text(''.join(out))
