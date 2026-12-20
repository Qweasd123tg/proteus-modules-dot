"""Exact ZXing verifier with authentic pinned JAR and real sha256sum on Linux."""
from pathlib import Path
import sys,tempfile,re,subprocess
before,after,jar=map(Path,sys.argv[1:4])
for modern,src in enumerate((before,after)):
    content=src.read_text()
    shell=re.search(r'^sha=[0-9a-f]{64}$',content,re.M)[0]+'\n'
    shell+=re.search(r'^valid_zxing\(\) \{\n.*?^\}',content,re.M|re.S)[0]+'\nvalid_zxing "$1"\n'
    with tempfile.TemporaryDirectory() as d:
        root=Path(d); raw=jar.read_bytes()
        for name in ('core.jar','core with spaces.jar','cores\\v1.jar','core\nv1.jar'):
            target=root/name
            for mode in ('valid','wrong','missing','directory'):
                if mode=='valid': target.write_bytes(raw)
                if mode=='wrong': target.write_bytes(raw[:-1])
                if mode=='missing': target.unlink()
                if mode=='directory': target.mkdir()
                result=subprocess.run(['bash','-euo','pipefail','-c',shell,'fixture',target],capture_output=True,timeout=4)
                expected=mode=='valid' and (modern or '\n' not in name)
                assert (result.returncode==0)==expected,(modern,name,mode,result)
            target.rmdir()
print('32 exact Bash verifier cases (valid/corrupt/missing/directory and four legitimate filenames)')
