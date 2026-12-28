"""Windows shutdown/suspend notifications revoke the in-memory consent epoch."""
import ctypes
import os
from ctypes import wintypes
from PySide6.QtCore import QAbstractNativeEventFilter, QObject, Slot, SLOT


class SleepReceiver(QObject):
    def __init__(self, engine, parent):
        super().__init__(parent)
        self.engine = engine

    @Slot(bool)
    def changed(self, sleeping):
        self.engine.stop()
        self.engine.capture_status = 'Sleep state changed. Press Start to resume.'


class SessionWatch:
    """A GUI heartbeat expires consent before post-sleep work can resume.

    macOS also delivers native sleep/session callbacks. Windows keeps the
    native event filter below. Linux lock state is checked by its adapter.
    """
    def __init__(self, engine, parent):
        import sys
        import time
        from PySide6.QtCore import QTimer
        self.engine = engine
        self.observers = []
        engine.gate.heartbeat_deadline = time.time() + 15
        self.timer = QTimer(parent)
        self.timer.timeout.connect(self.tick)
        self.timer.start(1000)
        parent.aboutToQuit.connect(self.close)
        if sys.platform.startswith('linux') and not engine.preview:
            from PySide6.QtDBus import QDBusConnection
            self.sleep_receiver = SleepReceiver(engine, parent)
            self.bus = QDBusConnection.systemBus()
            self.sleep_connected = self.bus.connect('org.freedesktop.login1', '/org/freedesktop/login1',
                'org.freedesktop.login1.Manager', 'PrepareForSleep', self.sleep_receiver, SLOT('changed(bool)'))
        if sys.platform == 'darwin' and not engine.preview:
            from AppKit import (NSWorkspace, NSWorkspaceWillSleepNotification,
                                NSWorkspaceDidWakeNotification, NSWorkspaceSessionDidResignActiveNotification)
            from Foundation import NSDistributedNotificationCenter
            center = NSWorkspace.sharedWorkspace().notificationCenter()
            self.callback = lambda notification: engine.stop()
            for name in (NSWorkspaceWillSleepNotification, NSWorkspaceDidWakeNotification,
                         NSWorkspaceSessionDidResignActiveNotification):
                self.observers.append((center, center.addObserverForName_object_queue_usingBlock_(name, None, None, self.callback)))
            distributed = NSDistributedNotificationCenter.defaultCenter()
            self.observers.append((distributed, distributed.addObserverForName_object_queue_usingBlock_(
                'com.apple.screenIsLocked', None, None, self.callback)))

    def close(self):
        self.timer.stop()
        for center, observer in self.observers:
            center.removeObserver_(observer)
        self.observers.clear()

    def tick(self):
        import time
        gate = self.engine.gate
        now = time.time()
        if gate.active and now > gate.heartbeat_deadline:
            self.engine.stop()
            self.engine.capture_status = 'Session interrupted. Press Start to resume.'
        gate.heartbeat_deadline = now + 15

class PowerEvents(QAbstractNativeEventFilter):
    def __init__(self,engine):
        super().__init__()
        self.engine=engine

    def handle(self,message,wparam):
        # QUERYENDSESSION, ENDSESSION, POWERBROADCAST: suspend / automatic resume.
        if message in (0x11,0x16) or (message==0x218 and wparam in (4,7,18)):
            self.engine.stop()
            self.engine.capture_status='Power nap detected. Press Start when you are back.'
        return message==0x11

    def nativeEventFilter(self,eventType,message):
        if os.name=='nt':
            msg=wintypes.MSG.from_address(int(message))
            if self.handle(msg.message,msg.wParam):
                return True,1
        return False,0
