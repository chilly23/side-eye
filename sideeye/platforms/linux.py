"""X11 metadata, XScreenSaver idle time, and logind session state.

No Wayland/XWayland fallback. Unknown session/metadata prevents capture.
"""
import ctypes
import ctypes.util
import os
import subprocess
from . import PlatformUnavailable


def session_unlocked():
    session = os.environ.get('XDG_SESSION_ID', '')
    if not session or not session.replace('_', '').isalnum():
        raise PlatformUnavailable('XDG_SESSION_ID is missing. Use an X11 login managed by systemd-logind.')
    try:
        result = subprocess.run(['loginctl', 'show-session', session, '-p', 'Active', '-p', 'LockedHint'],
                                capture_output=True, text=True, timeout=2, check=True)
    except (OSError, subprocess.SubprocessError) as error:
        raise PlatformUnavailable('Cannot read the desktop lock state; capture is stopped.') from error
    values = dict(line.split('=', 1) for line in result.stdout.splitlines() if '=' in line)
    if values.get('Active') not in ('yes', 'no') or values.get('LockedHint') not in ('yes', 'no'):
        raise PlatformUnavailable('Desktop lock state unavailable; capture is stopped.')
    return values['Active'] == 'yes' and values['LockedHint'] == 'no'


def idle_seconds():
    class Info(ctypes.Structure):
        _fields_ = [('window', ctypes.c_ulong), ('state', ctypes.c_int), ('kind', ctypes.c_int),
                    ('since', ctypes.c_ulong), ('idle', ctypes.c_ulong), ('mask', ctypes.c_ulong)]
    x11_path, xss_path = ctypes.util.find_library('X11'), ctypes.util.find_library('Xss')
    if not x11_path or not xss_path:
        raise PlatformUnavailable('Install the X11 and XScreenSaver runtime libraries.')
    x11, xss = ctypes.CDLL(x11_path), ctypes.CDLL(xss_path)
    x11.XOpenDisplay.argtypes = [ctypes.c_char_p]; x11.XOpenDisplay.restype = ctypes.c_void_p
    x11.XDefaultRootWindow.argtypes = [ctypes.c_void_p]; x11.XDefaultRootWindow.restype = ctypes.c_ulong
    x11.XCloseDisplay.argtypes = [ctypes.c_void_p]
    x11.XFree.argtypes = [ctypes.c_void_p]
    xss.XScreenSaverAllocInfo.restype = ctypes.POINTER(Info)
    xss.XScreenSaverQueryInfo.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(Info)]
    display = x11.XOpenDisplay(None)
    if not display:
        raise PlatformUnavailable('Cannot open the X11 display.')
    info = None
    try:
        info = xss.XScreenSaverAllocInfo()
        if not info or not xss.XScreenSaverQueryInfo(display, x11.XDefaultRootWindow(display), info):
            raise PlatformUnavailable('XScreenSaver idle information is unavailable.')
        return info.contents.idle / 1000.0
    finally:
        if info:
            x11.XFree(info)
        x11.XCloseDisplay(display)


def foreground():
    if not session_unlocked():
        return '', '', 0.0, False
    from Xlib import X, display
    connection = display.Display()
    try:
        active = connection.screen().root.get_full_property(connection.intern_atom('_NET_ACTIVE_WINDOW'), X.AnyPropertyType)
        if active is None or not len(active.value) or not active.value[0]:
            raise PlatformUnavailable('Active-window information is unavailable; capture is stopped.')
        window = connection.create_resource_object('window', int(active.value[0]))
        prop = window.get_full_property(connection.intern_atom('_NET_WM_NAME'), X.AnyPropertyType)
        title = prop.value.decode('utf-8', errors='replace') if prop is not None else window.get_wm_name()
        if title is None:
            raise PlatformUnavailable('Window title is unavailable; exclusions cannot be checked.')
        names = window.get_wm_class() or ('Unknown app',)
        return str(names[-1]), str(title), idle_seconds(), True
    finally:
        connection.close()
