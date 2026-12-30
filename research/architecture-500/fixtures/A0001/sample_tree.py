#!/usr/bin/env python3
"""Read-only Linux sampler for an explicitly launched synthetic benchmark PID."""
import argparse, collections, json, pathlib, re, time, os
P = pathlib.Path('/proc')
FIELDS = ('Pss','Pss_Anon','Pss_File','Pss_Shmem','Rss','SwapPss','Private_Clean','Private_Dirty')

def stat(pid):
    try:
        rest=(P/str(pid)/'stat').read_text().rsplit(')',1)[1].split()
        return int(rest[1]),int(rest[19]),int(rest[11])+int(rest[12])
    except (OSError,ValueError,IndexError): return None

def metrics(path, wanted):
    out={}
    for line in path.read_text().splitlines():
        key,sep,value=line.partition(':')
        if sep and key in wanted: out[key]=int(value.split()[0])
    return out

def full_maps(pid):
    vals=collections.defaultdict(lambda:collections.Counter())
    # Group by mapped file, not RSS from /proc/status. Never emit raw path names.
    kind='[other]'; pattern=re.compile(r'^[0-9a-f]+-[0-9a-f]+\s')
    for line in (P/str(pid)/'smaps').read_text().splitlines():
        if pattern.match(line):
            parts=line.split(maxsplit=5)
            s=parts[5] if len(parts)>5 else ''
            base=pathlib.Path(s).name if s.startswith('/') else ''
            if base.startswith(('libvulkan','libLLVM','libnvidia','libGL','libEGL','libgallium','libdrm')) or base.endswith('_dri.so'):
                kind=base
            else: kind='[other]'
        else:
            key,sep,value=line.partition(':')
            if sep and key in ('Pss','Rss','Private_Dirty','Private_Clean','Anonymous'):
                vals[kind][key]+=int(value.split()[0])
    return dict(vals)

def collect(root,root_start,maps=False):
    stats={int(q.name):s for q in P.iterdir() if q.name.isdecimal() and (s:=stat(int(q.name)))}
    if root not in stats or stats[root][1]!=root_start: return None
    children=collections.defaultdict(list)
    for pid,(ppid,start,ticks) in stats.items(): children[ppid].append(pid)
    stack=[root]; rows=[]; total=collections.Counter(); missing=[]
    while stack:
        pid=stack.pop(); stack.extend(children[pid]); s=stats[pid]
        try:
            d=P/str(pid); row=metrics(d/'smaps_rollup',FIELDS)
            row.update(metrics(d/'status',('RssAnon','RssFile','RssShmem')))
            if maps: row['driver_maps_kib']=full_maps(pid)
            row.update(pid=pid,start_ticks=s[1],cpu_ticks=s[2],comm=(d/'comm').read_text().strip())
            check=stat(pid)
            if check is None or check[1]!=s[1]: raise ProcessLookupError(pid)
        except (OSError,ValueError): missing.append(pid); continue
        for k in (*FIELDS,'RssAnon','RssFile','RssShmem'):
            if k in row: total[k]+=row[k]
        rows.append(row)
    return dict(rows=rows,sum_kib=dict(total),missing_pids=missing)

def main():
    p=argparse.ArgumentParser(); p.add_argument('pid',type=int); p.add_argument('--interval',type=float,default=.2); p.add_argument('--seconds',type=float,default=60); p.add_argument('--maps-once',type=float,help='elapsed seconds at which to add one smaps attribution snapshot')
    a=p.parse_args(); assert a.interval>=.05 and a.seconds>0
    s=stat(a.pid)
    if not s: p.error('PID not active')
    clock=os.sysconf('SC_CLK_TCK'); t0=time.monotonic(); maps_done=False
    while (t:=time.monotonic())-t0<a.seconds:
        include=a.maps_once is not None and not maps_done and t-t0>=a.maps_once
        data=collect(a.pid,s[1],include)
        if data is None: break
        maps_done |= include
        print(json.dumps(dict(elapsed_s=t-t0,hz=clock,**data)),flush=True)
        time.sleep(max(0,a.interval-(time.monotonic()-t)))
if __name__=='__main__': main()
