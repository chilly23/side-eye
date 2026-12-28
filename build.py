"""Build on the OS you are releasing for; PyInstaller is not a cross-compiler."""
import platform
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VERSION = '1.3.0'


def target():
    system = {'win32': 'windows', 'darwin': 'macos', 'linux': 'linux'}.get(sys.platform)
    if not system:
        raise SystemExit('Build on Windows, macOS or Linux.')
    machine = platform.machine().lower()
    arch = {'amd64': 'x64', 'x86_64': 'x64', 'aarch64': 'arm64', 'arm64': 'arm64'}.get(machine)
    if arch is None:
        raise SystemExit(f'Unsupported architecture: {machine}')
    return f'{system}-{arch}'


if __name__ == '__main__':
    label = target()
    destination = ROOT / 'release' / f'v{VERSION}' / label
    subprocess.run([sys.executable, '-m', 'unittest', 'discover', '-s', 'tests', '-v'], cwd=ROOT, check=True)
    subprocess.run([sys.executable, '-m', 'PyInstaller', '--noconfirm', '--distpath', str(destination),
                    '--workpath', str(ROOT / 'build' / label), 'Side-eye.spec'], cwd=ROOT, check=True)
    subprocess.run([sys.executable, 'package_release.py'], cwd=ROOT, check=True)
