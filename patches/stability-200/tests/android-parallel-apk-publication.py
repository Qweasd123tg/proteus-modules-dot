import os,sys,tempfile,subprocess,time
from pathlib import Path
def wait(path):
    end=time.monotonic()+4
    while not path.exists():
        assert time.monotonic()<end,path
        time.sleep(.01)
def run(src,fixed):
    block=src.read_text().split('"$tools/zipalign" -c -P 16 4 "$signed"\n',1)[1]
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)
        sh=p/'driver.sh'
        sh.write_text('''set -euo pipefail
cd "$1"
apk="$PWD/final.apk"
signed="$PWD/$2.apk"
mv() {
 if [[ "$3" == */A.apk.idsig ]]; then
   touch parked
   while [[ ! -e released ]]; do sleep .01; done
 fi
 command mv "$@"
}
'''+block)
        for a in ('A','B'):
            (p/(a+'.apk')).write_text(a)
            (p/(a+'.apk.idsig')).write_text(a)
        def start(a):
            return subprocess.Popen(['bash',sh,p,a],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        a=start('A')
        try:
            wait(p/'parked')
            b=start('B')
            try:
                if fixed:
                    time.sleep(.2)
                    assert b.poll() is None
                    assert (p/'final.apk').read_text()=='A'
                else:
                    assert b.wait(4)==0
                (p/'released').touch()
                assert a.wait(4)==0 and b.wait(4)==0
                got=tuple((p/f).read_text() for f in ('final.apk','final.apk.idsig'))
                assert got==(('B','B') if fixed else ('B','A')),got
            finally:
                if b.poll() is None: b.kill();b.wait()
        finally:
            if a.poll() is None: (p/'released').touch();a.wait(4)
for _ in range(3):
    run(Path(sys.argv[1]),False)
    run(Path(sys.argv[2]),True)
print('3 paired real Bash/mv/flock same-output publications: mismatched B/A -> coherent B/B')
