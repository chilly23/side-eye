"""macOS adapter. Native imports stay out of Windows/Linux builds."""
from . import PlatformUnavailable


def prepare():
    import Quartz
    if not Quartz.CGPreflightScreenCaptureAccess():
        Quartz.CGRequestScreenCaptureAccess()
        raise PlatformUnavailable('Allow Side-eye in System Settings → Privacy & Security → Screen Recording, then reopen and press Start.')


def foreground():
    import Quartz
    from AppKit import NSWorkspace
    if not Quartz.CGPreflightScreenCaptureAccess():
        raise PlatformUnavailable('Screen Recording permission is missing or revoked. Capture is stopped.')
    session = Quartz.CGSessionCopyCurrentDictionary()
    if not session or not session.get(Quartz.kCGSessionOnConsoleKey) or not session.get(Quartz.kCGSessionLoginDoneKey):
        return '', '', 0.0, False
    if session.get('CGSSessionScreenIsLocked', False):
        return '', '', 0.0, False
    app = NSWorkspace.sharedWorkspace().frontmostApplication()
    if app is None:
        raise PlatformUnavailable('Cannot identify the active application.')
    pid = app.processIdentifier()
    windows = Quartz.CGWindowListCopyWindowInfo(Quartz.kCGWindowListOptionOnScreenOnly, Quartz.kCGNullWindowID) or []
    for window in windows:
        if window.get(Quartz.kCGWindowOwnerPID) == pid and window.get(Quartz.kCGWindowLayer) == 0:
            title = window.get(Quartz.kCGWindowName)
            if title is None:
                raise PlatformUnavailable('Window title unavailable; capture is stopped because exclusions cannot be checked.')
            idle = Quartz.CGEventSourceSecondsSinceLastEventType(Quartz.kCGEventSourceStateCombinedSessionState, Quartz.kCGAnyInputEventType)
            return str(app.localizedName()), str(title), float(idle), True
    raise PlatformUnavailable('No readable foreground window; capture is stopped.')
