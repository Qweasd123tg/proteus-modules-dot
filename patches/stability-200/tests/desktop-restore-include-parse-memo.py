#!/usr/bin/env python3
"""Compare exact storage restore implementations on temporary profiles.

Run with both copies of settings-migration.py (before, then after).
Instrumentation counts calls but uses actual TOML parsing and Path.resolve.
"""
import json
import pathlib
import sys
import tempfile
from unittest.mock import patch

path=pathlib.Path(sys.argv[2])
old=pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")
new=path.read_text(encoding="utf-8")
Path=pathlib.Path
def ns(code):
    out={"__file__":str(path)}
    exec(compile(code,str(path),"exec"),out)
    return out
with tempfile.TemporaryDirectory(prefix="proteus-w36-include-facts-") as tmp:
    home=Path(tmp)
    shape_results=[]
    for label,code in (("baseline",old),("candidate",new)):
        source=ns(code)
        folder=home/"layered"
        folder.mkdir(exist_ok=True)
        names=()
        original={}
        def layer(file,prev):
            value=("include = "+json.dumps(prev)+"\n").encode() if prev else b'[modules]\nsession_storage = "sqlite"\n'
            file.write_bytes(value)
            original[file]=file.read_bytes()
        for i in range(11):
            current=(f"layer{i}-left.toml",f"layer{i}-right.toml")
            for name in current:
                layer(folder/name,names)
            names=current
        root=folder/"config.toml"
        layer(root,names)
        unreachable=folder/"unreachable.toml"
        original[unreachable]=b'not valid toml!'
        counts=[0,0]
        decode=source["structured"]
        actual_resolve=Path.resolve
        def count_decode(*args):
            counts[0]+=1
            return decode(*args)
        def count_edge(addr,*args,**kw):
            counts[1]+=1
            return actual_resolve(addr,*args,**kw)
        with patch.dict(source,structured=count_decode),patch.object(Path,"resolve",count_edge):
            assert source["storage_updates"](original,home,profiles=(root,))=={root:original[root]}
        shape_results.append(counts)
        print(f"{label}: 23 distinct inputs (+ unreachable malformed), {counts[0]} actual parses, {counts[1]} actual edge resolutions, output unchanged")
        for change in ("content","alias"):
            d=home/(label+"-"+change)
            d.mkdir()
            a,b=d/"a.config.toml",d/"b.config.toml"
            first=d/"first.toml"
            second=d/"second.toml"
            first.write_text('[modules]\nsession_storage = "sqlite"\n')
            new_content='[modules]\ncontext = "simple"\n'
            second.write_text(new_content)
            include=d/"alias.toml"
            include.symlink_to(first.name)
            reads=[]
            real=source["read_settings"]
            def read_live(candidate):
                reads.append(candidate)
                value=real(candidate)
                if len(reads)==1:
                    if change=="alias":
                        include.unlink()
                        include.symlink_to(second.name)
                    else:
                        first.write_text(new_content)
                return value
            incoming={a:b'include = "alias.toml"\n',b:b'include = "alias.toml"\n'}
            with patch.dict(source,read_settings=read_live):
                updated=source["storage_updates"](incoming,home)
            assert reads==[first,second if change=="alias" else first],reads
            assert updated[a]==incoming[a] and b'session_storage = "conversation"' in updated[b]
        d=home/label
        d.mkdir()
        a,b,c=d/"a.toml",d/"b.toml",d/"c.toml"
        cyclic={a:b'include = ["b.toml", "c.toml"]\n',b:b'include = "c.toml"\n',c:b'include = "b.toml"\n'}
        try:
            source["storage_updates"](cyclic,home,profiles=(a,))
        except ValueError as error:
            assert str(error)==f"Circular config include: {b}",error
        else:
            raise AssertionError("missed cycle")
        shadow={a:b'include = ["b.toml", "c.toml"]\n',b:b'[modules]\nsession_storage = "sqlite"\n',c:b'name = "fallback"\n'}
        try:
            source["storage_updates"](shadow,home,profiles=(a,c))
        except ValueError as error:
            assert f"upgrading {c} would override inherited storage" in str(error),error
        else:
            raise AssertionError("missed shadow")
        malformed={a:b'include = "c.toml"\n',c:b'not valid toml!'}
        try:
            source["storage_updates"](malformed,home,profiles=(a,))
        except ValueError:
            pass
        else:
            raise AssertionError("missed malformed visited input")
    assert shape_results==[[4095,4094],[23,4094]],shape_results
print("Live bytes and live symlink alias observed independently on both visits; ordering, deep cycle and malformed checks remain")
