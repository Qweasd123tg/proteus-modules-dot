import os, json, sys
from pathlib import Path
root=Path.cwd()
mode=os.environ['FAKE_MODE']
with (root/'trace').open('a') as out:
    print(json.dumps([sys.argv,str(root),dict(os.environ)],sort_keys=True),file=out)
args=sys.argv[1:]
assert args[:2]==['--profile','dev'] and args[-1]=='--print-artifacts'
assert args[2:-1] in ([],['--package','skill-pack'],['--package','session-storage'])
if mode=='error':
    print("synthetic packager exit")
    sys.exit(7)
if mode=='bad':
    print("{malformed")
elif mode=='missing':
    print("{}")
else:
    names=args[3:4] if len(args)>3 else ['skill-pack','session-storage','model-pack']
    print(json.dumps({k:str(root/'выход с пробелом'/k) for k in names}))

