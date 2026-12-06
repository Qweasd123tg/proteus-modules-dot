"""Create checkpoint from a copy of the CLOSED synthetic carrier, never opening original SQLite."""
import fcntl, hashlib, json, os, shutil, sqlite3
from contextlib import closing
from pathlib import Path
os.umask(0o077)
p=Path(__file__).resolve().parent
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def dump(f,j): f.write_text(json.dumps(j,indent=2)+'\n')
status=json.loads((p/'native-test.json').read_text())
dest=Path(status['destination']); assert status['status']=='passed' and status['returncode']==0
root=dest.parent.parent; assert root.parent==p
orig=[x for x in dest.rglob('conversation.sqlite')]; assert len(orig)==1
db=orig[0]; owner_lock=list(dest.rglob('*.write.lock')); assert len(owner_lock)==1
def stock():return {str(f.relative_to(dest)):sha(f) for f in dest.rglob('*') if f.is_file()}
copy=root/'oracle-closed-checkpoint'; copy.mkdir(mode=0o700)
img=copy/db.name
with owner_lock[0].open('rb') as hold:
 fcntl.flock(hold.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
 before=stock(); assert before==status['destination_files']
 original_files=[db,db.with_name(db.name+'-wal'),db.with_name(db.name+'-shm')]
 assert all(f.is_file() and not f.is_symlink() for f in original_files)
 for f in original_files:
  target=copy/f.name; shutil.copyfile(f,target); assert sha(target)==sha(f) and not target.samefile(f)
 assert stock()==before
 with closing(sqlite3.connect('file:'+str(img)+'?mode=rw',uri=True)) as con:
  check=con.execute('pragma wal_checkpoint(FULL)').fetchone()
  assert check[0]==0 and check[1]>0 and check[2]==check[1]
 assert sorted(i.name for i in copy.iterdir())==[img.name]
 after=stock(); assert after==before
img.chmod(0o400)
manifest=root/'oracle-closed-checkpoint.json'
dump(manifest,dict(format='pr11ai-closed-sqlite-set/v1', source_root=str(dest),source_set=before,source_after=after,
                   slot_lock_readonly_exclusive_available=True,checkpoint_on_copy_only=True,checkpoint='FULL',returned_busy_log_checkpointed=list(check),
                   source_main_sha256=sha(db),source_wal_sha256=sha(original_files[1]),source_shm_sha256=sha(original_files[2]),
                   checkpoint_image=str(img),checkpoint_sha256=sha(img),checkpoint_bytes=img.stat().st_size,
                   runtime_observation=status['receipt'],runtime_observation_sha256=status['receipt_sha256']))
print(manifest,sha(manifest),img,sha(img),check,img.stat().st_size,sep='\n')
