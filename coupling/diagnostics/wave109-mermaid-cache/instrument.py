from pathlib import Path
for v in ("before","after"):
    path = Path(v,"packages/mermaid-render/src")
    temp = Path(v,"probe")
    temp.mkdir(exist_ok=True)
    for name in ("main.rs", "worker.rs"):
        Path(temp, name).write_bytes(Path(path, name).read_bytes())
    s=Path(path,"cache.rs").read_text()
    match=".map(|entry| entry.bytes).sum::<usize>()"
    assert s.count(match)==2
    s=s.replace(match,".map(|entry| { SUM_VISITS.with(|v| v.set(v.get() + 1)); entry.bytes }).sum::<usize>()",1)
    Path(temp,"cache.rs").write_text(s + "\n" + Path("probe-fragment.rs").read_text())
