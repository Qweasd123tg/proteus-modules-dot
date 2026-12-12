import collections,json,pathlib,subprocess,sys
extensions=set("rs ts tsx js mjs cjs py sh c cpp h zig go css swift kt ps1 bash".split())
refs=dict(zip(('core','modules','desktop','extensions'),sys.argv[1:],strict=True))
out={}
for name,ref in refs.items():
    cmd=['git','-C',str(pathlib.Path('proteus-rust')/name)]
    def git(*a):return subprocess.check_output(cmd+list(a))
    tree=git('ls-tree','-rz',ref)
    stats=collections.Counter()
    details=collections.Counter()
    with subprocess.Popen(cmd+['cat-file','--batch'],stdin=subprocess.PIPE,stdout=subprocess.PIPE) as p:
        for entry in tree.split(b'\0'):
            if not entry:continue
            meta,bpath=entry.split(b'\t',1)
            mode,kind,oid=meta.split()
            path=bpath.decode()
            if kind!=b'blob' or mode==b'120000' or path.rsplit('.',1)[-1].lower() not in extensions:continue
            parts=path.lower().split('/'); dirs=set(parts[:-1]); file=parts[-1]
            if dirs&{'vendor','third_party','node_modules','generated','dist'} or file.endswith(('.min.js','.bundle.js')): group='vendor_or_generated_path'
            elif dirs&{'tests','test','fixtures','benches','examples','testdata'} or file in {'tests.rs','test.rs'} or file.startswith('test_') or file.endswith(('_test.rs','.test.ts','.test.js','.spec.ts')):group='tests_examples'
            elif ((dirs&{'scripts','.github','build','tools'}) and 'src' not in dirs) or file=='build.rs':group='tooling'
            else:group='remaining'
            p.stdin.write(oid+b'\n');p.stdin.flush()
            _,_,size=p.stdout.readline().split()
            payload=p.stdout.read(int(size))
            assert p.stdout.read(1)==b'\n'
            loc=payload.count(b'\n')+int(bool(payload) and not payload.endswith(b'\n'))
            stats[group]+=loc
            stats['physical_total']+=loc
            stats['file_count']+=1
            if path.endswith('.rs'):stats['rust_total']+=loc
            if group=='remaining':
                stats['nonblank_remaining']+=sum(bool(line.strip()) for line in payload.split(b'\n'))
                bucket='/'.join(parts[:3 if parts[0]=='src' else 2])
                details[bucket]+=loc
        p.stdin.close()
        assert not p.wait()
    out[name]={'ref':git('rev-parse',ref).decode().strip(),**stats,'remaining_areas':dict(details)}
print(json.dumps(out,indent=2,sort_keys=True))
