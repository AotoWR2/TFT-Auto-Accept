"""Collect notices from the exact installed dependency versions at build time."""
from importlib.metadata import distribution
from pathlib import Path
import shutil
import sys

root = Path(__file__).resolve().parent
output = root / 'dist/v1.1/TFTQueue/licenses'
shutil.copytree(root / 'third-party', output, dirs_exist_ok=True)
shutil.copyfile(Path(sys.base_prefix) / 'LICENSE.txt', output / 'Python.txt')
for name in ('LICENSE', 'SIGNING.md'):
    shutil.copyfile(root/name, output.parent/name)
packages = [line.split('==')[0] for line in (root/'requirements.txt').read_text().splitlines() if line.strip()]
packages.extend(['shiboken6','PySide6_Essentials','typing_extensions','PyInstaller'])
info = ['Third-party components and build tools',
        'Qt, PySide6 and Shiboken are distributed under LGPL v3. See the enclosed LGPL and GPL texts.',
        'Qt sources: https://download.qt.io/archive/qt/',
        'PySide6 and Shiboken sources: https://download.qt.io/official_releases/QtForPython/',
        'The Qt libraries are dynamically linked. The included licenses apply to their respective components.']
for package in packages:
    dist = distribution(package)
    info.append(f'{package} {dist.version}')
    for file in dist.files or []:
        if '.dist-info/' not in str(file) or not file.name.lower().startswith(('license','copying','notice')):
            continue
        if 'Qt-Commercial' in file.name:
            continue
        target = output / package / Path(*file.parts[1:])
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(dist.locate_file(file),target)
(output/'NOTICE.txt').write_text('\n'.join(info)+'\n', encoding='utf-8')
