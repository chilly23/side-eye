"""Assemble notices, editable source and a checksummed portable release."""
import hashlib
import importlib.metadata
import json
import shutil
import sys
import zipfile
import tarfile
from build import VERSION, target
from pathlib import Path

ROOT=Path(__file__).resolve().parent
LABEL=target()
RELEASE=ROOT/'release'/f'v{VERSION}'/LABEL/('Side-eye.app' if sys.platform == 'darwin' else 'Side-eye')
ENTRY=RELEASE/('Contents/MacOS/Side-eye' if sys.platform == 'darwin' else 'Side-eye.exe' if sys.platform == 'win32' else 'Side-eye')
if not ENTRY.is_file():
    raise SystemExit('Build the executable first')
DOCS=RELEASE/'Contents/Resources' if sys.platform == 'darwin' else RELEASE
DOCS.mkdir(parents=True,exist_ok=True)
for name in ('README.md','USER_GUIDE.md','CROSS_PLATFORM.md','RELEASE_NOTES.md','requirements.lock'):
    shutil.copy2(ROOT/name,DOCS/name)
licenses=DOCS/'licenses'
licenses.mkdir(exist_ok=True)
for path in (ROOT/'licenses').glob('*.txt'):
    shutil.copy2(path,licenses/path.name)
shutil.copy2(ROOT/'sideeye/assets/LUCIDE-LICENSE.txt',licenses/'Lucide.txt')
for package in ('PySide6-Essentials','PySide6-Addons','PySide6-WebEngine','shiboken6','Pillow','pyinstaller','keyring','python-xlib','pyobjc-core','pyobjc-framework-Cocoa','pyobjc-framework-Quartz','SecretStorage','jeepney','cryptography','cffi'):
    try:
        dist=importlib.metadata.distribution(package)
    except importlib.metadata.PackageNotFoundError:
        continue
    for item in dist.files or []:
        if 'license' in str(item).lower() or 'copying' in str(item).lower():
            path=Path(dist.locate_file(item))
            if path.is_file():
                dest=licenses/package/Path(str(item))
                dest.parent.mkdir(parents=True,exist_ok=True)
                shutil.copy2(path,dest)
python_license=Path(sys.base_prefix)/'LICENSE.txt'
if python_license.exists():
    shutil.copy2(python_license,licenses/'Python.txt')
(licenses/'NOTICE.txt').write_text('Side-eye uses dynamically linked Qt for Python (PySide6 / Shiboken, LGPLv3 or commercial), Pillow (HPND), Python (PSF), PyInstaller bootloader (GPL with distribution exception), Lucide icons (ISC / MIT), React (MIT), OGL (MIT), and React Bits (MIT + Commons Clause). Qt WebEngine includes Chromium; upstream third-party notices: https://doc.qt.io/qt-6/qtwebengine-3rdparty.html.\nAdditional native adapters use python-xlib (LGPL), PyObjC (MIT), keyring (MIT) and SecretStorage (BSD); their installed notices are included where available. Runtime components are dynamically linked and replaceable in _internal (macOS: Contents/Frameworks). Source for Side-eye is included in source.zip. Qt source and license details: https://code.qt.io/ and https://www.qt.io/licensing/open-source-lgpl-obligations.\n',encoding='utf-8')
with zipfile.ZipFile(DOCS/'source.zip','w',zipfile.ZIP_DEFLATED) as archive:
    for base in ('sideeye','web','build_hooks','licenses','tests','.github'):
        for path in (ROOT/base).rglob('*'):
            if path.is_file() and '__pycache__' not in path.parts and 'node_modules' not in path.parts:
                archive.write(path,path.relative_to(ROOT))
    for name in ('.gitignore','README.md','USER_GUIDE.md','CROSS_PLATFORM.md','RELEASE_NOTES.md','build.py','requirements.lock','requirements.txt','run.py','build.cmd','build.ps1','package_release.py','Start Side-eye.cmd','version_info.txt','Side-eye.spec'):
        archive.write(ROOT/name,name)
(DOCS/'installed-packages.txt').write_text('\n'.join(sorted(f'{d.metadata["Name"]}=={d.version}' for d in importlib.metadata.distributions())),encoding='utf-8')
manifest={}
for path in sorted(RELEASE.rglob('*')):
    if path.is_file() and not path.is_symlink() and path.name!='SHA256SUMS.json':
        with path.open('rb') as stream:
            manifest[str(path.relative_to(RELEASE))]=hashlib.file_digest(stream,'sha256').hexdigest()
(DOCS/'SHA256SUMS.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
archive=ROOT/'release'/f'Side-eye-{VERSION}-{LABEL}'
if sys.platform == 'win32':
    archive=Path(str(archive)+'.zip')
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as bundle:
        for path in sorted(RELEASE.rglob('*')):
            if path.is_file():
                bundle.write(path,Path(RELEASE.name)/path.relative_to(RELEASE))
else:
    # tar preserves the executable bits and framework symlinks in macOS bundles.
    archive=Path(str(archive)+'.tar.gz')
    with tarfile.open(archive,'w:gz',dereference=False) as bundle:
        bundle.add(RELEASE,arcname=RELEASE.name)
with archive.open('rb') as stream:
    digest=hashlib.file_digest(stream,'sha256').hexdigest()
Path(str(archive)+'.sha256').write_text(f'{digest}  {archive.name}\n')
print(f'Release: {archive}\nSize: {archive.stat().st_size/1024**2:.1f} MiB\nSHA256: {digest}')
