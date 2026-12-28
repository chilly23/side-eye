import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from sideeye.platforms import Desktop, PlatformUnavailable, backend_name, data_directory
from sideeye.analysis import Cancelled, Gate
from sideeye.engine import Engine
from sideeye.settings import DEFAULTS, load, save
from sideeye import credentials


class PlatformTests(unittest.TestCase):
    def test_backends(self):
        self.assertEqual(backend_name('win32', {}), 'windows')
        self.assertEqual(backend_name('darwin', {}), 'macos')
        self.assertEqual(backend_name('linux', {'DISPLAY': ':0'}), 'linux')

    def test_unsupported_sessions_fail_closed(self):
        for system, env in [('linux', {}), ('linux', {'DISPLAY': ':0', 'WAYLAND_DISPLAY': 'wayland-0'}),
                            ('linux', {'DISPLAY': ':0', 'XDG_SESSION_TYPE': 'wayland'}), ('freebsd', {})]:
            with self.subTest(system=system, env=env), self.assertRaises(PlatformUnavailable):
                backend_name(system, env)

    def test_data_locations(self):
        home = Path(tempfile.gettempdir()) / 'home'
        self.assertEqual(data_directory('darwin', {}, home), home / 'Library/Application Support/Side-eye')
        self.assertEqual(data_directory('linux', {'XDG_DATA_HOME': 'relative'}, home), home / '.local/share/Side-eye')
        self.assertEqual(data_directory('linux', {'XDG_DATA_HOME': str(home / 'data')}, home), home / 'data/Side-eye')
        self.assertEqual(data_directory('win32', {'LOCALAPPDATA': str(home)}, home), home / 'Side-eye')

    def test_prepare_rejects_locked_desktop(self):
        with patch('sideeye.platforms.backend_name', return_value='windows'), \
             patch.object(Desktop, 'foreground', return_value=('', '', 0, False)), self.assertRaises(PlatformUnavailable):
            Desktop().prepare()

    def test_linux_lock_hints(self):
        from sideeye.platforms.linux import session_unlocked
        with patch.dict(os.environ, {'XDG_SESSION_ID': '3'}):
            for output, expected in [('Active=yes\nLockedHint=no', True), ('Active=yes\nLockedHint=yes', False),
                                     ('Active=no\nLockedHint=no', False)]:
                with patch('sideeye.platforms.linux.subprocess.run', return_value=SimpleNamespace(stdout=output)):
                    self.assertEqual(session_unlocked(), expected)
            with patch('sideeye.platforms.linux.subprocess.run', return_value=SimpleNamespace(stdout='Active=yes')), \
                 self.assertRaises(PlatformUnavailable):
                session_unlocked()

    def test_macos_requests_permission_only_in_prepare(self):
        from sideeye.platforms.macos import prepare, foreground
        quartz = Mock()
        quartz.CGPreflightScreenCaptureAccess.return_value = False
        with patch.dict(sys.modules, {'Quartz': quartz, 'AppKit': Mock()}):
            with self.assertRaises(PlatformUnavailable):
                foreground()
            quartz.CGRequestScreenCaptureAccess.assert_not_called()
            with self.assertRaises(PlatformUnavailable):
                prepare()
            quartz.CGRequestScreenCaptureAccess.assert_called_once()

    def test_macos_locked_session_returns_no_metadata(self):
        from sideeye.platforms.macos import foreground
        quartz = Mock(kCGSessionOnConsoleKey='console', kCGSessionLoginDoneKey='login')
        quartz.CGPreflightScreenCaptureAccess.return_value = True
        quartz.CGSessionCopyCurrentDictionary.return_value = {'console': True, 'login': True, 'CGSSessionScreenIsLocked': True}
        with patch.dict(sys.modules, {'Quartz': quartz, 'AppKit': Mock()}):
            self.assertEqual(foreground(), ('', '', 0.0, False))
            quartz.CGWindowListCopyWindowInfo.assert_not_called()


class ConsentTests(unittest.TestCase):
    def engine(self, desktop=None, preview=False):
        return Engine(SimpleNamespace(recovery_notice=''), dict(DEFAULTS), desktop=desktop or Mock(), preview=preview)

    def test_unavailable_start_does_not_enable_network(self):
        desktop = Mock()
        desktop.prepare.side_effect = PlatformUnavailable('Permission denied')
        engine = self.engine(desktop)
        engine.start()
        self.assertFalse(engine.gate.active)
        self.assertEqual(engine.capture_status, 'Permission denied')
        desktop.grab.assert_not_called()

    def test_preview_never_requests_permissions(self):
        desktop = Mock()
        engine = self.engine(desktop, True)
        engine.start()
        desktop.prepare.assert_not_called()
        self.assertFalse(engine.gate.active)

    def test_old_epoch_cannot_resume(self):
        gate = Gate()
        epoch = gate.start()
        gate.stop()
        gate.start()
        with self.assertRaises(Cancelled):
            gate.check(epoch)

    def test_sleep_heartbeat_revokes_consent(self):
        gate = Gate()
        epoch = gate.start()
        gate.heartbeat_deadline = time.time() - 1
        with self.assertRaises(Cancelled):
            gate.check(epoch)
        self.assertFalse(gate.active)

    def test_lock_stops_capture_and_analysis(self):
        desktop = Mock()
        engine = self.engine(desktop)
        engine.gate.start()
        def foreground():
            engine.exit_event.set()  # exactly one iteration
            return '', '', 0, False
        desktop.foreground.side_effect = foreground
        engine.capture_loop()
        self.assertFalse(engine.gate.active)
        desktop.grab.assert_not_called()

    def test_capability_failure_keeps_worker_available_for_retry(self):
        desktop = Mock()
        engine = self.engine(desktop)
        engine.gate.start()
        def foreground():
            if desktop.foreground.call_count == 1:
                raise PlatformUnavailable('Temporary permission failure')
            engine.exit_event.set()
            return '', '', 0, False
        desktop.foreground.side_effect = foreground
        with patch.object(engine.exit_event, 'wait', side_effect=lambda delay: engine.gate.start()):
            engine.capture_loop()
        self.assertEqual(desktop.foreground.call_count, 2)
        desktop.grab.assert_not_called()


class CredentialTests(unittest.TestCase):
    def test_keychain_reference_is_not_the_secret(self):
        backend = Mock()
        backend.get_password.return_value = 'synthetic-test-secret'
        with patch.object(credentials.sys, 'platform', 'darwin'), patch.object(credentials, 'native_keyring', return_value=backend):
            reference = credentials.protect('synthetic-test-secret')
            self.assertTrue(reference.startswith(credentials.PREFIX))
            self.assertNotIn('synthetic-test-secret', reference)
            self.assertEqual(credentials.protect(reference, True), 'synthetic-test-secret')

    def test_locked_keychain_has_no_plaintext_fallback(self):
        backend = Mock()
        backend.set_password.side_effect = RuntimeError('locked')
        with patch.object(credentials.sys, 'platform', 'linux'), patch.object(credentials, 'native_keyring', return_value=backend), \
             self.assertRaises(ValueError):
            credentials.protect('synthetic-test-secret')

    @unittest.skipUnless(sys.platform == 'win32', 'Windows native credential test')
    def test_windows_existing_dpapi_format_roundtrip(self):
        encrypted = credentials.protect('synthetic-test-secret')
        self.assertNotIn('synthetic-test-secret', encrypted)
        self.assertEqual(credentials.protect(encrypted, True), 'synthetic-test-secret')

    def test_settings_roundtrip(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            settings = dict(DEFAULTS, model='test-model')
            save(root, settings)
            self.assertEqual(load(root), settings)
            self.assertFalse((root / 'settings.json.tmp').exists())


if __name__ == '__main__':
    unittest.main()
