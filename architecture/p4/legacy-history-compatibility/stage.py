"""Native legacy compatibility matrix staging only. Run with python -B, on synthetic immutable inputs."""
import argparse, hashlib, importlib.util, json, os, re, sys
from pathlib import Path

def require(ok, reason):
    if not ok: raise ValueError(reason)
def digest(raw): return hashlib.sha256(raw).hexdigest()
def checked(p, pin=None):
    require(p.is_file() and p==p.resolve(), 'missing/indirect: '+p.name)
    x=p.read_bytes()
    if pin: require(digest(x)==pin, 'unexpected digest: '+p.name)
    return x
def load(name,p,h):
    checked(p,h); mod=importlib.util.spec_from_file_location(name,p)
    m=importlib.util.module_from_spec(mod);mod.loader.exec_module(m);return m
def manifest(pairs): return digest(''.join(f'{k}\t{h}\n' for k,h in sorted(pairs)).encode('ascii'))
def inode(p):
    st=p.stat()
    return (st.st_dev,st.st_ino)
def copy_one(src,dest):
    data=checked(src);dest.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with dest.open('xb') as f:f.write(data)
    require(checked(dest)==data and inode(src)!=inode(dest),'shared or unequal copy')
def write(p,obj):
    with p.open('x') as f: json.dump(obj,f,indent=2); f.write('\n')

def main(a):
    require(sys.dont_write_bytecode and not sys.flags.optimize,'use python -B without -O')
    src=a.archive.resolve(strict=True);out=a.case.absolute()
    require(not out.exists() and out.resolve()==out and not out.is_relative_to(src) and not src.is_relative_to(out),'fresh separate destination required')
    g=load('verify',a.verifier.resolve(),'04ddd68dbf9f8c43649749bc32526339e92dd9ba553418979e6e7c9fc97f198f')
    gate=load('gate',a.gate.resolve(),'7660b6b347cf4dd7fe1b458a41683e84c0aa28dae88ec0cca27fbb67b8d26042')
    out.mkdir(mode=0o700)
    caches={'jsonl':'4ce0726460a402def756f0e47470f3b32989db9b8d3bd89adc5573e0b2bf6841',
            'sqlite':'d44423102f87385f387187408335daa7e1f383cc66233910a41605490e042552'}
    ind={'jsonl':'a4807902c168cd2ff3fc51995aff38af7b802ff70ac8f0f124b75d848303b61f',
         'sqlite':'9f7e0aba7a234eb693780f6d2b0a86e0d9fd328860769b6ecb322033e21fe062'}
    receipt={'http_executed':False,'runtime_cache_hits':'not tested','runtime_attachment_relocation':'not tested','cases':[]}
    inode_sets={b:set() for b in caches}
    for arm in ('without-cache','with-cache'):
        a.case=out/arm;_,case,plans=gate.preflight(a,g)
        for plan in plans:
            b=plan['backend'];s,rows,display=g.historical(src,b);z=Path(plan['directory']);key=str(s)
            canon=list(g.paths(s,b));copied=list(g.paths(z,b))
            aux=[s/'.storage-metadata.json',*sorted((s/'.metadata-objects').glob('*.json'))]
            checked(aux[0],ind[b]);require(len(aux)==4, 'unexpected metadata set')
            for p in aux[1:]:checked(p,p.stem)
            for p in aux:
                q=z/p.relative_to(s);copy_one(p,q);copied.append(q)
            cache=sorted(s.glob('.storage-cache-*.json')); require(len(cache)==8, 'unexpected cache set')
            pairs=[];source_paths=0
            for p in cache:
                require(re.fullmatch(r'\.storage-cache-[0-9a-f]{64}\.json',p.name),'bad cache name')
                data=checked(p);pairs.append((p.name,digest(data)))
                desc=json.loads(json.loads(data)['source']['session']['key'])
                require(desc['path']==key,'unexpected source locator');source_paths+=1
                if arm=='with-cache':
                    q=z/p.name;copy_one(p,q);copied.append(q)
            require(manifest(pairs)==caches[b],'cache manifest drift')
            observed=list(z.glob('.storage-cache-*.json'))
            require(len(observed)==(8 if arm=='with-cache' else 0),'case cache count')
            require(not(z/'.storage-catalog-v1.json').exists(),'catalog was meant to be omitted in both arms')
            orig={inode(x) for x in canon+aux+cache}; dest={inode(x) for x in copied}
            require(len(dest)==len(copied) and not (dest&(orig|inode_sets[b])),'shared inode across cases')
            require(all(x.stat().st_nlink==1 for x in copied),'linked destination')
            inode_sets[b]|=dest
            # Check all canonical inputs again after staging; destination attachment provenance is physical, not semantic.
            g.historical(src,b)
            receipt['cases'].append(dict(arm=arm,backend=b,canonical_files=4,metadata_files=4,projection_caches=len(observed),
                origin_cache_manifest_sha256=caches[b],archived_cache_original_locator_count=source_paths,
                canonical_rows=len(rows),messages=len(display),revision=4,png_bytes=copied[3].stat().st_size,
                png_sha256=digest(checked(copied[3],g.PNG)),all_copies_independent=True,
                all_staged_files_sha256=manifest([(os.path.relpath(p,z.parent),digest(checked(p))) for p in copied])))
    write(out/'matrix-receipt.json',receipt)
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ['archive','case','gate','verifier','reference','storage','model-source']:
        ap.add_argument('--'+k,type=Path,required=k in ('archive','case','gate','verifier'))
    main(ap.parse_args())
