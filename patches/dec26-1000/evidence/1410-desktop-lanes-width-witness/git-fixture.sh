#!/usr/bin/env bash
set -euo pipefail
# Independent synthetic Git fixture; no user repo or working branch touched.
dir=$(mktemp -d /tmp/w-lane-width-real-git.XXXXXX)
git -C "$dir" init -q
python - <<'PY' | git -C "$dir" fast-import --quiet
base=1700000000
def commit(branch,mark,t,prev):
 print("commit refs/heads/"+branch)
 print("mark :"+str(mark))
 print("author Synthetic Test <test@example.invalid> "+str(t)+" +0000")
 print("committer Synthetic Test <test@example.invalid> "+str(t)+" +0000")
 msg="Synthetic branch fixture "+str(mark)
 print("data "+str(len(msg)));print(msg)
 if prev: print("from :"+str(prev))
 print()
commit("main",1,base,None)
last=[1]*64
for depth in range(50):
 for branch in range(64):
  k=2+depth*64+branch
  commit("branch-%02d"%branch,k,base+k,last[branch])
  last[branch]=k
print("done")
PY
git -C "$dir" log -z --max-count=3200 --skip=0 --no-show-signature --decorate=full --format='%H%x00%P' --date-order --branches --remotes --tags -- > w-lane-width-witness/git-log.bin
printf 'Synthetic Git fixture: %s\n' "$dir"
