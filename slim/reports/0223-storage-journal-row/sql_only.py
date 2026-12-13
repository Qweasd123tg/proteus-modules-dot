"""Source-only SQL witness for cf544e60. No Rust code, file databases or worker run."""
from hashlib import sha256
from pathlib import Path
import re
import uuid
import sqlite3
from struct import pack

from oracle import rows, uid

P = Path(__file__).resolve().parent
S = P / 'base/storage/record-store/src'
parent = (S / 'sqlite_conversation.rs').read_text()
canonical = (S / 'sqlite_conversation/canonical.rs').read_text()
sqlrows = (S / 'sqlite_rows.rs').read_text()
patch = (P / 'candidate.patch').read_bytes()
assert sha256(patch).hexdigest() == 'e80ec180a2416da4891da23b623a3a8a376c5d32ccb0d95c4cf00416f22296b9'
added = '\n'.join(v[1:] for v in patch.decode().splitlines() if v.startswith('+') and not v.startswith('+++'))
assert added.count('sqlite_rows::insert_next(')==1
assert '[ordinal, current, ordinal - 1, previous]' in added
assert 'bytes.extend_from_slice(&previous.to_be_bytes());' in added
assert 'bytes.extend_from_slice(&current.to_be_bytes());' in added
assert 'bytes.extend_from_slice(hash.as_ref());' in added
assert 'bytes.extend_from_slice(body);' in added
assert 'append.previous == head' in canonical and 'append.current.session_seq - base' in canonical
assert 'previous.session_seq.checked_add(1) == Some(current.session_seq)' in canonical
assert 'let sequence = head.sequence + 1;' in parent
def update(s):
    [q]=re.findall(r'"(UPDATE conversation_head SET sequence=\?1,history_revision=\?2\s+WHERE singleton=1 AND sequence=\?3 AND history_revision=\?4)"',s)
    return q
def normalized(q):
    return ' '.join(q.split())
queries = list(map(update,(parent,canonical,added)))
assert len({normalized(v) for v in queries})==1
[head_ddl]=re.findall(r'const HEAD_SCHEMA: &str = "(CREATE TABLE conversation_head [^"]+)";',parent)
assert 'sequence INTEGER PRIMARY KEY CHECK(sequence>0), record_id TEXT UNIQUE NOT NULL, payload BLOB NOT NULL' in sqlrows
journal_ddl = 'CREATE TABLE journal (sequence INTEGER PRIMARY KEY CHECK(sequence>0), record_id TEXT UNIQUE NOT NULL, payload BLOB NOT NULL)'
insert = 'INSERT INTO journal(sequence,record_id,payload) VALUES(?1,?2,?3)'
assert insert in sqlrows
data = list(rows())
assert len(data)==32
assert [r[16:48].hex() for r in data]==re.findall('^    "([0-9a-f]{64})",$',(P/'gate.rs').read_text(),re.M)
M = (1<<63)-1
pairs = refused = 0
for i,(base,hist) in enumerate([(0,0),(61_000,4),((1<<41)+1,(1<<33)+3),(M-4,M-2)]):
    for canon in (0,1):
        result=[]
        for new in (0,1):
            query=queries[2 if new else canon]
            db=sqlite3.connect(':memory:',isolation_level=None)
            db.execute(journal_ddl)
            db.execute(head_ddl)
            db.execute('INSERT INTO conversation_head VALUES(1,?,?,?,?,?,?,?,0,?)',('sqlite-conversation-attempt/v1','s','l','t','g',hist,'a'*64,hist))
            for n in range(1,5):
                prev = hist+n//2
                curr = hist+(n+1)//2
                logical = base+n if canon else n
                head = logical-1
                ordinal = logical-base if canon else logical
                expected = data[16*canon+4*i+n-1]
                old_values = (ordinal,curr,head-base if canon else head,prev)
                new_values = (ordinal,curr,ordinal-1,prev)
                assert old_values==new_values
                params = new_values if new else old_values
                key = str(uuid.UUID(bytes=uid(i,10+n)))
                body = bytes((j*73+i*29+n*41)&255 for j in range([1,32,8193,16385][n-1]))
                packed = pack('>Q',prev) + pack('>Q',curr) + expected[16:48] + body
                assert packed==expected
                # Isolated SQL only: provisional insert then failed CAS must be rollback-capable.
                for wrong in (2,3):
                    db.execute('BEGIN IMMEDIATE')
                    db.execute(insert,(ordinal,key,packed))
                    wrong_args=list(params)
                    wrong_args[wrong] -= 1
                    assert db.execute(query,wrong_args).rowcount==0
                    db.execute('ROLLBACK')
                    assert db.execute('SELECT count(*) FROM journal').fetchone()==(n-1,)
                    assert db.execute('SELECT sequence,history_revision FROM conversation_head').fetchone()==(n-1,prev)
                    refused+=1
                db.execute('BEGIN IMMEDIATE')
                db.execute(insert,(ordinal,key,packed))
                assert db.execute(query,params).rowcount==1
                db.execute('COMMIT')
                assert db.execute('SELECT sequence,history_revision FROM conversation_head').fetchone()==(n,curr)
            result.append(db.execute('SELECT * FROM journal ORDER BY sequence').fetchall())
            db.close()
        assert result[0]==result[1]
        pairs+=len(result[0])
print(f'SQL-only: sqlite {sqlite3.sqlite_version}; {pairs} row pairs; {refused} failed conditional updates with explicit rollback.')
print('oracle payload digest',sha256(b''.join(data)).hexdigest())
print('No Rust code or workers executed.')
