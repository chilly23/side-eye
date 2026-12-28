from __future__ import annotations

import shutil
import threading
import time
from datetime import datetime

from .analysis import Analyzer, Cancelled, Client, Gate
from .settings import protect
from .platforms import Desktop, PlatformUnavailable




class Engine:
    def __init__(self, store, settings, preview=False, desktop=None):
        self.store, self.settings, self.preview = store, settings, preview
        self.gate = Gate()
        self.desktop = desktop or Desktop()
        self.exit_event = threading.Event()
        self.wake = threading.Event()
        self.capture_status = 'Inactive · nothing captured or sent'
        if store.recovery_notice:
            self.capture_status=store.recovery_notice
        if settings.get('settings_notice'):
            self.capture_status = settings['settings_notice']
        self.analysis_status = 'Waiting for your say-so.'
        self.threads = []

    def launch_workers(self):
        if not self.preview:
            for work in (self.capture_loop, self.analysis_loop):
                thread = threading.Thread(target=work, daemon=True)
                thread.start()
                self.threads.append(thread)

    def start(self):
        if self.preview:
            self.capture_status = 'Preview only · no capture or connection'
            return
        if not self.gate.active:
            try:
                self.desktop.prepare()
            except PlatformUnavailable as error:
                self.stop()
                self.capture_status = str(error)
                return
            except Exception as error:
                self.stop()
                self.capture_status = 'Desktop support unavailable. Check the platform requirements in USER_GUIDE.md.'
                return
            self.gate.start()
            self.capture_status = 'Starting · one screenshot every 5 seconds'
            self.wake.set()

    def stop(self):
        self.gate.stop()
        self.capture_status = 'Inactive · nothing captured or sent'
        self.analysis_status = 'Stopped. Pending images stay local.'
        self.wake.set()

    def close(self):
        self.stop()
        self.exit_event.set()
        self.wake.set()

    def capture_loop(self):
        while not self.exit_event.is_set():
            if not self.gate.active:
                self.exit_event.wait(0.2)
                continue
            epoch = self.gate.epoch
            started = time.monotonic()
            try:
                app, title, idle, unlocked = self.desktop.foreground()
                if not unlocked:
                    self.stop()
                    self.capture_status = 'Desktop locked · press Start to resume'
                elif any(word.casefold() in title.casefold() for word in self.settings['excluded_titles'] if word.strip()):
                    self.capture_status = 'Private window · capture skipped'
                elif (self.store.stats(datetime.now().date().isoformat())['total_bytes'] >= self.settings['max_gib'] * 1024**3
                      or shutil.disk_usage(self.store.root).free < 512 * 1024**2):
                    self.capture_status = 'Storage limit · capture paused; reports can still finish'
                else:
                    with self.gate.lock:
                        self.gate.check(epoch)
                        image = self.desktop.grab()
                        try:
                            self.store.add(image, datetime.now().astimezone(), app, title, idle)
                        finally:
                            image.close()
                        self.capture_status = 'Watching · saved locally every 5 seconds'
            except Cancelled:
                pass
            except PlatformUnavailable as error:
                self.stop()
                self.capture_status = str(error)
            except Exception as error:
                self.stop()
                self.capture_status = f'Capture unavailable ({type(error).__name__}) · press Start to retry'
            self.exit_event.wait(max(0, 5 - (time.monotonic() - started)))

    def analysis_loop(self):
        while not self.exit_event.is_set():
            self.wake.wait(60)
            self.wake.clear()
            if not self.gate.active:
                continue
            epoch = self.gate.epoch
            try:
                settings = dict(self.settings)
                client = None
                if settings['endpoint'] and settings['model']:
                    client = Client(self.gate, settings['endpoint'], settings['model'], protect(settings['encrypted_key'], decrypt=True))
                def status(text):
                    if self.gate.active and self.gate.epoch == epoch:
                        self.analysis_status = text
                analyzer = Analyzer(self.store, self.gate, client, status)
                self.store.recover(datetime.now().date().isoformat())
                for day in self.store.pending(datetime.now().date()):
                    try:
                        analyzer.process(day, datetime.now().date(), epoch)
                    except Cancelled:
                        raise
                    except Exception as error:
                        status(f'{day}: saved locally; retry pending ({type(error).__name__}).')
            except Cancelled:
                pass
            except Exception as error:
                if self.gate.active and self.gate.epoch == epoch:
                    self.analysis_status = (str(error) if isinstance(error, RuntimeError)
                                            else f'Analysis waiting ({type(error).__name__}). Check Connection; retries in a minute.')
