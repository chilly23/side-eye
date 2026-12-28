import argparse
import os
import sys
import tempfile
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description='Side-eye desktop companion. Always starts inactive.')
    parser.add_argument('--preview', action='store_true', help='Synthetic UI; no capture or model access')
    parser.add_argument('--render-preview', type=Path, help='Render synthetic report offscreen, then exit')
    parser.add_argument('--data-dir', type=Path, help='Override the local private data directory')
    parser.add_argument('--background', action='store_true', help='Show only tray/pet; still inactive')
    args = parser.parse_args()
    if args.render_preview:
        os.environ['QT_QPA_PLATFORM'] = 'offscreen'
        os.environ['QTWEBENGINE_CHROMIUM_FLAGS'] = os.environ.get('QTWEBENGINE_CHROMIUM_FLAGS', '') + ' --disable-gpu'
    from PySide6.QtCore import QLockFile, QTimer, QCoreApplication, QEvent
    from PySide6.QtGui import QFontDatabase
    from PySide6.QtWidgets import QApplication, QMessageBox
    from .engine import Engine
    from .settings import load
    from .store import Store
    from .ui import Window
    from .lifecycle import PowerEvents, SessionWatch
    from .platforms import data_directory
    app = QApplication(sys.argv[:1])
    # The offscreen Qt platform does not enumerate Windows fonts itself.
    if args.render_preview and sys.platform == 'win32':
        fonts = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts'
        for name in ('segoeui.ttf', 'segoeuib.ttf', 'segoeuii.ttf', 'georgia.ttf'):
            QFontDatabase.addApplicationFont(str(fonts / name))
    app.setApplicationName('Side-eye')
    app.setQuitOnLastWindowClosed(False)
    preview = args.preview or bool(args.render_preview)
    temp = tempfile.TemporaryDirectory(prefix='side-eye-preview-') if preview else None
    default = data_directory()
    root = Path(temp.name) if temp else (args.data_dir or default)
    root.mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(root / 'side-eye.lock'))
    lock.setStaleLockTime(0)
    if not lock.tryLock(100):
        QMessageBox.information(None, 'Side-eye is already here', 'Use the Side-eye icon in your system tray.')
        return 0
    try:
        engine = Engine(Store(root), load(root), preview=preview)
        window = Window(engine)
        power_events = PowerEvents(engine)
        app.installNativeEventFilter(power_events)
        session_watch = SessionWatch(engine, app)
        app.commitDataRequest.connect(lambda manager: engine.stop())
        from PySide6.QtWidgets import QSystemTrayIcon
        if preview or not QSystemTrayIcon.isSystemTrayAvailable():
            window.show()
        engine.launch_workers()
        app.aboutToQuit.connect(engine.close)
        if args.render_preview:
            window.example()
            def render():
                args.render_preview.parent.mkdir(parents=True, exist_ok=True)
                window.grab().save(str(args.render_preview))
                window.quit()
            QTimer.singleShot(2000, render)
        result = app.exec()
        for thread in engine.threads:
            thread.join(timeout=1)
        window.pet.deleteLater()
        window.deleteLater()
        QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
        return result
    finally:
        lock.unlock()
        if temp:
            temp.cleanup()


if __name__ == '__main__':
    raise SystemExit(main())
