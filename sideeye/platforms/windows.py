import ctypes
import os
from ctypes import wintypes

def foreground():
    if os.name != 'nt':
        return 'Unknown', '', 0.0, False
    user = ctypes.windll.user32
    kernel = ctypes.windll.kernel32
    user.OpenInputDesktop.restype = wintypes.HANDLE
    user.GetForegroundWindow.restype = wintypes.HWND
    user.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user.SwitchDesktop.argtypes = [wintypes.HANDLE]
    user.CloseDesktop.argtypes = [wintypes.HANDLE]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    desktop = user.OpenInputDesktop(0, False, 0x0100)
    unlocked = bool(desktop and user.SwitchDesktop(desktop))
    if desktop:
        user.CloseDesktop(desktop)
    if not unlocked:
        return '', '', 0.0, False
    hwnd = user.GetForegroundWindow()
    title = ctypes.create_unicode_buffer(1024)
    user.GetWindowTextW(hwnd, title, len(title))
    pid = wintypes.DWORD()
    user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    process = kernel.OpenProcess(0x1000, False, pid.value)
    app = 'Unknown app'
    if process:
        try:
            name = ctypes.create_unicode_buffer(4096)
            size = wintypes.DWORD(len(name))
            if kernel.QueryFullProcessImageNameW(process, 0, name, ctypes.byref(size)):
                app = os.path.basename(name.value)
        finally:
            kernel.CloseHandle(process)
    class LastInput(ctypes.Structure):
        _fields_ = [('size', wintypes.UINT), ('tick', wintypes.DWORD)]
    last = LastInput(ctypes.sizeof(LastInput), 0)
    user.GetLastInputInfo(ctypes.byref(last))
    idle = ((kernel.GetTickCount() - last.tick) & 0xffffffff) / 1000
    return app, title.value, idle, unlocked

