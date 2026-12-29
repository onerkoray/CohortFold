"""Produce deterministic unsigned ZIPs from the frozen manifest, without upload."""
from pathlib import Path
from hashlib import sha256
import sys
import zipfile
sys.path.insert(0,str(Path(__file__).resolve().parent))
from check import check, need, ROOT
from check_archives import verify

def make():
    check()
    output = Path(sys.argv[1]).resolve()
    need(not output.is_relative_to(ROOT), 'choose an output outside the source tree')
    output.mkdir(parents=True,exist_ok=True)
    need(not any(output.iterdir()),'use an empty output directory')
    version = (ROOT/'VERSION').read_text().strip()
    sums = []
    for name,folder,top in [('Source',ROOT,'CohortFold'),('Web',ROOT/'web','CohortFold-Web')]:
        files = {'SHA256SUMS':(folder/'SHA256SUMS').read_bytes()}
        for line in files['SHA256SUMS'].decode('ascii').splitlines():
            digest,path=line.split('  ',1)
            f=folder/path
            need(f.resolve().is_relative_to(folder) and f.is_file() and not f.is_symlink(),path)
            data=f.read_bytes()
            need(sha256(data).hexdigest()==digest and path not in files,path)
            files[path]=data
        dest=output/f'CohortFold-{name}-{version}.zip'
        with zipfile.ZipFile(dest,'x') as z:
            for path,data in sorted(files.items()):
                info=zipfile.ZipInfo(top+'/'+path,(1980,1,1,0,0,0))
                info.create_system=3
                info.external_attr=(0o100755 if path.endswith('.sh') else 0o100644)<<16
                z.writestr(info,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
        with zipfile.ZipFile(dest) as z:
            need(z.testzip() is None and len(z.namelist())==len(files),dest)
            for path,data in files.items():
                need(z.read(top+'/'+path)==data,path)
        sums.append(sha256(dest.read_bytes()).hexdigest()+'  '+dest.name+'\n')
    (output/'SHA256SUMS').write_bytes(''.join(sums).encode('ascii'))
    verify(output, version)
    print(''.join(sums))


if __name__ == '__main__':
    make()
