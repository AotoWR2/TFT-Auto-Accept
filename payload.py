"""Pin every Inno Setup payload file and cross-check the portable archive."""
import hashlib
from pathlib import Path
import sys
import zipfile


def digest(stream):
    return hashlib.file_digest(stream, "sha256").hexdigest()


def manifest(root):
    entries = {}
    for path in sorted(root.rglob('*')):
        if path.is_symlink() or path.is_junction():
            raise ValueError('Links are not allowed in release payloads')
        if path.is_file():
            name = path.relative_to(root).as_posix()
            if any(ch in name for ch in '{}";\r\n'):
                raise ValueError('Unsafe installer filename')
            with path.open('rb') as stream:
                entries[name] = digest(stream)
    if 'TFTQueue.exe' not in entries:
        raise ValueError('Missing application')
    return entries


def render(root, entries):
    lines = []
    for name, sha in entries.items():
        dest = str(Path('{app}') / Path(name).parent)
        lines.append(f'''Source: "{root / name}"; DestDir: "{dest}"; Flags: ignoreversion; AfterInstall: CheckPayload('{sha}')''')
    return ('\n'.join(lines)+'\n').encode('utf-8-sig')


def verify_zip(path, entries):
    with zipfile.ZipFile(path) as archive:
        remaining = {'TFTQueue/'+name:sha for name,sha in entries.items()}
        for entry in archive.infolist():
            if entry.is_dir():
                continue
            with archive.open(entry) as stream:
                if digest(stream) != remaining.pop(entry.filename):
                    raise ValueError('Portable file mismatch')
        if remaining:
            raise ValueError('Incomplete portable archive')


if __name__ == '__main__':
    root = Path('dist/v1.1/TFTQueue')
    entries = manifest(root)
    include = Path('dist/payload.iss')
    content = render(root, entries)
    if sys.argv[1:] == ['--verify']:
        if include.read_bytes() != content:
            raise ValueError('Application changed during packaging')
        verify_zip('dist/TFTQueue-1.1-portable-x64.zip', entries)
        print(f'Checked all {len(entries)} payload files.')
    else:
        include.write_bytes(content)
