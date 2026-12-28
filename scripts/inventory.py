"""Renew manifests only after reviewing Git-tracked inputs."""
from pathlib import Path
from hashlib import sha256
import subprocess

root=Path(__file__).resolve().parents[1]
names=subprocess.check_output(['git','ls-files','-z'],cwd=root).decode('utf8').split('\0')[:-1]
if not names or subprocess.run(['git','diff','--quiet'],cwd=root).returncode:
    raise SystemExit('Stage reviewed changes first')
for n in names:
    path=root/n
    if path.is_symlink() or not path.is_file() or path.resolve()!=path:
        raise SystemExit('Unexpected path in checkout')
for part in ['engine','web','']:
    base=root/part
    inventory=base/'SHA256SUMS'
    rows=[]
    for n in sorted(names):
        f=root/n
        if not f.is_relative_to(base) or f==inventory or (part=='web' and f.name in ('kit.json','.kit-icons')):
            continue
        rows.append(sha256(f.read_bytes()).hexdigest()+'  '+f.relative_to(base).as_posix()+'\n')
    if not rows or inventory.relative_to(root).as_posix() not in names:
        raise SystemExit('Missing component or manifest')
    inventory.write_bytes(''.join(rows).encode('ascii'))
