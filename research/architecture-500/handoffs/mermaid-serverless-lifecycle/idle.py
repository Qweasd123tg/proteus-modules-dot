from pathlib import Path
exec(Path('bench.py').read_text().split('for edges,n in')[0])
for edges,n in [(1,6),(30,4)]:
 p=start()
 try:
  for s in work(n,edges):run_job(p,s)
  for wait in (0,1,4):
   if wait:time.sleep(wait)
   print(edges,n,'elapsed after final reply accumulated',wait,pss(p),flush=True)
 finally:stop(p)
 print('child_retired',p.poll(),not Path(f'/proc/{p.pid}').exists(),flush=True)
