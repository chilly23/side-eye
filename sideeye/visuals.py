"""Native glass surfaces and bounded motion; utility glyphs are Lucide (ISC)."""
import ctypes
import math
import os
import time
from pathlib import Path

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QWidget

ASSETS = Path(__file__).parent / 'assets'


def icon(name, color='#ffffff', size=20):
    source = (ASSETS / f'{name}.svg').read_text('utf-8')
    source = source.replace('currentColor', color).replace('stroke-width="2"', 'stroke-width="1.6"')
    pix = QPixmap(size*2, size*2)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    QSvgRenderer(source.encode()).render(painter)
    painter.end()
    pix.setDevicePixelRatio(2)
    return QIcon(pix)


def native_backdrop(widget):
    if os.name != 'nt':
        return False
    try:
        hwnd = ctypes.c_void_p(int(widget.winId()))
        dark, rounded, acrylic = ctypes.c_int(1), ctypes.c_int(2), ctypes.c_int(3)
        dwm = ctypes.windll.dwmapi
        dwm.DwmSetWindowAttribute(hwnd,20,ctypes.byref(dark),4)
        dwm.DwmSetWindowAttribute(hwnd,33,ctypes.byref(rounded),4)
        # Windows substitutes an opaque material when transparency effects are off.
        # Preserve usable background transparency instead of that opaque fallback.
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                    r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize') as key:
                enabled=bool(winreg.QueryValueEx(key,'EnableTransparency')[0])
        except OSError:
            enabled=True
        if not enabled:
            none=ctypes.c_int(1)
            dwm.DwmSetWindowAttribute(hwnd,38,ctypes.byref(none),4)
            return False
        # Accent acrylic works with Qt's layered, frameless client surface.
        # DWM's system backdrop alone can return success without blurring it.
        class Accent(ctypes.Structure):
            _fields_=[('state',ctypes.c_int),('flags',ctypes.c_uint32),
                      ('color',ctypes.c_uint32),('animation',ctypes.c_uint32)]
        class Composition(ctypes.Structure):
            _fields_=[('attribute',ctypes.c_int),('data',ctypes.c_void_p),('size',ctypes.c_size_t)]
        setter=getattr(ctypes.windll.user32,'SetWindowCompositionAttribute',None)
        if setter:
            none=ctypes.c_int(1)
            dwm.DwmSetWindowAttribute(hwnd,38,ctypes.byref(none),4)
            accent=Accent(4,0,0x20101010,0)
            data=Composition(19,ctypes.cast(ctypes.pointer(accent),ctypes.c_void_p),ctypes.sizeof(accent))
            setter.argtypes=[ctypes.c_void_p,ctypes.POINTER(Composition)]
            setter.restype=ctypes.c_int
            if setter(hwnd,ctypes.byref(data)):
                return True
        return dwm.DwmSetWindowAttribute(hwnd,38,ctypes.byref(acrylic),4) == 0
    except (OSError, AttributeError):
        return False
