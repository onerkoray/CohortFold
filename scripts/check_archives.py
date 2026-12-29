"""Offline consistency check for the two curated ZIPs. No extraction or code loading."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import zipfile

MAX_BYTES = 64 * 1024 * 1024
BUILD_ONLY = {'kit.json', '.kit-icons'}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def safe(name):
    return (re.fullmatch(r'[a-zA-Z0-9_./+@-]+', name)
            and all(p and not p.endswith('.') and p.casefold() not in
                    {'.git', '.env', '.venv', '.vercel', 'node_modules', '__pycache__', 'target'}
                    for p in name.split('/'))
            and not name.lower().endswith(('.key', '.pem', '.p12', '.zlv', '.private.json',
                                           '.pyc', '.log', '.sqlite', '.zip', '.pdf', '.tex')))


def validate(files):
    require('SHA256SUMS' in files, 'missing inventory')
    entries = set()
    for line in files['SHA256SUMS'].decode('ascii').splitlines():
        digest, sep, name = line.partition('  ')
        require(sep and safe(name) and name not in entries and name != 'SHA256SUMS',
                'invalid or duplicate inventory entry')
        require(name in files and sha256(files[name]).hexdigest() == digest, 'digest mismatch')
        entries.add(name)
    require(entries and entries == files.keys() - {'SHA256SUMS'}, 'inventory coverage')


def tree(files, prefix):
    return {k[len(prefix):]: v for k, v in files.items() if k.startswith(prefix)}


def read_zip(path, top):
    require(not path.is_symlink() and path.is_file() and path.stat().st_size <= MAX_BYTES,
            'archive type or size')
    with zipfile.ZipFile(path) as z:
        items = z.infolist()
        require(0 < len(items) <= 2000 and not z.comment
                and sum(i.file_size for i in items) <= MAX_BYTES, 'archive bounds or comment')
        seen = set()
        files = {}
        for item in items:
            name = item.filename
            require(name == item.orig_filename and name.startswith(top + '/') and safe(name)
                    and name.casefold() not in seen, 'unsafe or duplicate archive member')
            seen.add(name.casefold())
            mode = 0o100755 if name.endswith('.sh') else 0o100644
            require(item.external_attr >> 16 == mode and item.create_system == 3
                    and item.date_time == (1980, 1, 1, 0, 0, 0)
                    and not (item.extra or item.comment or item.flag_bits)
                    and item.compress_type == zipfile.ZIP_DEFLATED, 'unexpected member metadata')
            files[name[len(top)+1:]] = z.read(item)
    validate(files)
    return files


def parity(source, web, version):
    require(source['VERSION'].decode('ascii').strip() == version, 'distribution version')
    engine = tree(source, 'engine/')
    validate(engine)
    site = tree(source, 'web/')
    for name in BUILD_ONLY:
        site.pop(name)
    require(site == web, 'source/web content mismatch')
    studio = web['studio.html']
    require(studio == engine['dist/studio/ZeroLeak-Studio.html'], 'Studio mismatch')
    info = json.loads(engine['dist/studio/build-info.json'])
    require(info['version'] == engine['VERSION'].decode('ascii').strip(), 'engine version')
    for data, meta in [(studio, info['artifacts']['ZeroLeak-Studio.html']),
                       (engine['dist/studio/index.html'], info['artifacts']['index.html']),
                       (engine['dist/zeroleak_wasm.wasm'], info['wasm'])]:
        require(meta == {'bytes': len(data), 'sha256': sha256(data).hexdigest()}, 'build metadata')
    require(all(version.encode() in web[f] for f in
                ('index.html', 'guide.html', 'trust.html', 'studio.html', 'NOTICE.txt')), 'stale site')


def verify(folder, version):
    require(re.fullmatch(r'\d+\.\d+\.\d+-rc\.\d+', version), 'unexpected version')
    files = {}
    for kind, top in [('Source', 'CohortFold'), ('Web', 'CohortFold-Web')]:
        path = folder / f'CohortFold-{kind}-{version}.zip'
        files[kind] = read_zip(path, top)
    sums = ''.join(sha256(path.read_bytes()).hexdigest() + '  ' + path.name + '\n'
                   for path in (folder / f'CohortFold-{k}-{version}.zip' for k in files))
    require((folder / 'SHA256SUMS').read_bytes() == sums.encode('ascii'), 'release checksums')
    parity(files['Source'], files['Web'], version)
    print('PASS curated Source and Web archives, nested inventories, Studio and version')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('directory', type=Path)
    cli.add_argument('version')
    args = cli.parse_args()
    verify(args.directory, args.version)
