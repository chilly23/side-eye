# -*- mode: python ; coding: utf-8 -*-
import sys

native_imports = (['AppKit', 'Quartz', 'Foundation', 'keyring.backends.macOS'] if sys.platform == 'darwin'
                  else ['Xlib.display', 'keyring.backends.SecretService'] if sys.platform.startswith('linux') else [])


a = Analysis(
    ['run.py'],
    pathex=[],
    binaries=[],
    datas=[('sideeye/assets', 'sideeye/assets'), ('USER_GUIDE.md', '.')],
    hiddenimports=native_imports,
    hookspath=['build_hooks'],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
# Debug resources are not used by the release Qt WebEngine runtime.
a.datas = [entry for entry in a.datas if '.debug.' not in entry[0]]
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='Side-eye',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    version='version_info.txt' if sys.platform == 'win32' else None,
    icon=['sideeye/assets/side-eye.ico'] if sys.platform == 'win32' else None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='Side-eye',
)
if sys.platform == 'darwin':
    app = BUNDLE(coll, name='Side-eye.app', bundle_identifier='app.sideeye.desktop',
                 info_plist={'NSHighResolutionCapable': True,
                             'NSHumanReadableCopyright': 'See bundled third-party notices.',
                             'CFBundleShortVersionString': '1.3.0',
                             'CFBundleVersion': '1.3.0'})
