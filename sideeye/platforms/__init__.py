"""Desktop portability seam. Imports native code only for the selected OS."""
import os
import sys
from pathlib import Path


class PlatformUnavailable(RuntimeError):
    pass


def data_directory(system=None, env=None, home=None):
    system = system or sys.platform
    env = os.environ if env is None else env
    home = Path.home() if home is None else Path(home)
    if system == 'win32':
        return Path(env.get('LOCALAPPDATA', home / 'AppData/Local')) / 'Side-eye'
    if system == 'darwin':
        return home / 'Library/Application Support/Side-eye'
    xdg = env.get('XDG_DATA_HOME', '')
    return (Path(xdg) if xdg and Path(xdg).is_absolute() else home / '.local/share') / 'Side-eye'


def backend_name(system=None, env=None):
    system = system or sys.platform
    env = os.environ if env is None else env
    if system == 'win32':
        return 'windows'
    if system == 'darwin':
        return 'macos'
    if system.startswith('linux'):
        if env.get('WAYLAND_DISPLAY') or env.get('XDG_SESSION_TYPE', '').lower() == 'wayland':
            raise PlatformUnavailable('Wayland capture is not supported. Use an X11 desktop session. Reports and preview still work.')
        if not env.get('DISPLAY'):
            raise PlatformUnavailable('Capture needs an interactive X11 desktop; DISPLAY is missing.')
        return 'linux'
    raise PlatformUnavailable('Capture is supported on Windows, macOS and Linux X11 only.')


def platform_notice():
    try:
        name = backend_name()
    except PlatformUnavailable as error:
        return str(error)
    return {'windows': 'Windows desktop capture · account-protected API key',
            'macos': 'macOS · Screen Recording permission required · Keychain API key',
            'linux': 'Linux X11 · logind session and XScreenSaver required · Secret Service API key'}[name]


class Desktop:
    """Small shared interface: prepare(), foreground(), grab()."""
    def prepare(self):
        name = backend_name()
        if name == 'macos':
            from .macos import prepare
            prepare()
        # Validate metadata/lock capability without taking a screenshot.
        if not self.foreground()[3]:
            raise PlatformUnavailable('Desktop is locked or inactive. Unlock it before pressing Start.')

    def foreground(self):
        name = backend_name()
        if name == 'windows':
            from .windows import foreground
        elif name == 'macos':
            from .macos import foreground
        else:
            from .linux import foreground
        return foreground()

    def grab(self):
        from PIL import ImageGrab
        name = backend_name()
        if name == 'windows':
            return ImageGrab.grab(all_screens=True)
        if name == 'macos':
            # Pillow's macOS path captures the primary display. This is disclosed.
            with ImageGrab.grab() as image:
                return image.convert('RGB')
        # Disable fallback screenshot executables/portals. X11 root only.
        with ImageGrab.grab(xdisplay='') as image:
            return image.convert('RGB')
