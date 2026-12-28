# How Side-eye runs across desktop operating systems

Start with **sideeye/platforms/__init__.py → Desktop**. This is the small interface to reuse as a pattern in other applications:

```python
desktop.prepare()       # Check permissions and capabilities on explicit Start
app, title, idle, unlocked = desktop.foreground()
image = desktop.grab()  # Returns a Pillow image; caller must close it
```

The engine uses that interface; it does not call Win32, Cocoa or X11 itself. Tests inject a fake Desktop, so consent and failure behavior can be exercised without recording anyone's screen.

```text
Shared Qt UI / reports / storage / model client
                      |
                Shared Engine
                      |
                Desktop interface
             /        |        \
         Windows    macOS     Linux X11
          Win32   AppKit/Quartz  Xlib/logind/Xss
```

## Code map

| File / symbol | Responsibility |
| --- | --- |
| sideeye/platforms/__init__.py: Desktop, backend_name | Select native implementation lazily; reject unsupported sessions explicitly. |
| sideeye/platforms/__init__.py: data_directory | Choose Windows, macOS or XDG application data folder. |
| sideeye/platforms/windows.py: foreground | Win32 window/process, idle and input-desktop state. |
| sideeye/platforms/macos.py: prepare, foreground | macOS permission request, active application/window and session metadata. |
| sideeye/platforms/linux.py: foreground, session_unlocked, idle_seconds | X11 window metadata, logind lock hints and XScreenSaver idle time. |
| sideeye/credentials.py: protect, native_keyring | Same API for DPAPI or native keychain references; never fall back to plaintext. |
| sideeye/windows_credentials.py | Existing Windows DPAPI implementation, isolated from other imports. |
| sideeye/lifecycle.py: PowerEvents, SessionWatch | Native interruption events plus a shared consent-expiry heartbeat. |
| sideeye/engine.py: Engine.start, capture_loop | Shared permission checks, exclusion rules, storage limits and capture scheduling. |
| sideeye/__main__.py: main | Shared Qt application, data directory, tray fallback and synthetic preview. |
| sideeye/visuals.py: native_backdrop | Optional Windows appearance enhancement with a portable fallback. |
| requirements.lock | Direct dependency pins and OS-specific environment markers. Not a complete transitive lock. |
| Side-eye.spec | Shared PyInstaller recipe; native imports and macOS .app wrapping. |
| build.py, package_release.py | Host-native build and release assembly, notices/source/checksums. |
| .github/workflows/build.yml | Windows/macOS/Linux build matrix. No automatic public release publishing. |

Qt/PySide supplies the shared UI. Desktop capture, credential storage, paths and operating-system events still need native adapters. The principle is to share behavior and isolate capabilities, rather than scatter OS checks through every screen.

## Build and run

Use Python 3.11 on the OS/architecture you intend to distribute. [PyInstaller is not a cross-compiler](https://pyinstaller.org/en/stable/usage.html). A Windows .exe cannot be turned into a macOS app simply by changing an extension.

Windows PowerShell:

```powershell
python -m venv .release-env
.\.release-env\Scripts\python.exe -m pip install -r requirements.lock pyinstaller==6.22.3
.\.release-env\Scripts\python.exe build.py
```

macOS / Linux:

```sh
python3 -m venv .release-env
.release-env/bin/python -m pip install -r requirements.lock pyinstaller==6.22.3
.release-env/bin/python build.py
```

Ubuntu build/runtime packages include libegl1, libgl1, libxss1, libxcb-cursor0, libxkbcommon-x11-0, libnss3 and libasound2t64. Recording also requires a logged-in X11 desktop, working logind hints and a configured Secret Service keyring. CI is a packaging check, not a substitute for real desktop capture tests.

Bundled web assets are already present. When changing their source, use `npm --prefix web ci` and `npm --prefix web run build` before packaging. Node is not required on end-user machines.

`build.py` runs unit tests, builds to release/v1.3.0/<os>-<architecture>/, then packages. Windows uses ZIP. Unix packages use tar.gz so executable modes and macOS framework symlinks survive extraction. Archives include user docs, notices, editable source, installed-package inventory and hashes. Linux/macOS artifacts are produced only on their native runners. The workflow is checked in but has not been run from this workspace.

Source preview: `python -m sideeye --preview`. Automated synthetic rendering: `python -m sideeye --render-preview docs/preview.png`. Neither mode captures a desktop or contacts a model.

## Boundaries and next-platform checklist

The app does not support Wayland capture: it explicitly rejects Wayland/XWayland because the required consent/metadata model differs. [Pillow's capture API](https://pillow.readthedocs.io/en/stable/reference/ImageGrab.html) also differs by platform: all_screens is Windows-only. macOS primary-display coverage is disclosed rather than claimed as equivalent.

For a new platform, implement Desktop's contract, native credential storage and interruption handling. Verify permission denial/revocation, Start/Stop, lock/unlock, sleep/resume, multiple displays, missing tray, keychain failure, exclusion titles and package launch on a clean machine. Missing or unreliable capabilities should produce a clear error and leave consent off.

Before public macOS/Linux release, perform those native acceptance checks and record OS, desktop version, architecture and results. macOS session lock hints are not a complete public API contract; native notification behavior needs particular scrutiny. Linux LockedHint accuracy depends on the desktop. Signing/notarization and a chosen app-source license remain release-owner tasks.

Further references: [Qt for Python deployment](https://doc.qt.io/qtforpython-6/deployment/index.html), [native keyring backends](https://keyring.readthedocs.io/en/stable/), [logind session API](https://www.freedesktop.org/software/systemd/man/latest/org.freedesktop.login1.html).
