# Side-eye 1.3.0 — User guide

Side-eye is a voluntary desktop activity journal for the person using the computer. It saves screen snapshots while enabled and can summarize them with your chosen vision model. It is not a clinical tool, an employee performance score, or a complete record of your activity.

## Release status and requirements

One shared application, with a native package for each operating system and processor. Windows has local automated and synthetic UI checks. macOS and Linux implementations still need native acceptance testing; framework compatibility does not establish tested Side-eye support.

| Platform | Target | Requirements and capture coverage |
| --- | --- | --- |
| Windows | Windows 10 1809+ / Windows 11, x64 | All displays; Windows account protects saved keys. |
| macOS | macOS 14.4+, Apple Silicon initially | Primary display; Screen Recording permission and unlocked Keychain. Native tests pending. |
| Linux | Ubuntu 24.04 x64, X11 | X11 root display; systemd-logind, XDG_SESSION_ID, XScreenSaver, EWMH window manager, Secret Service keyring. Native tests pending. |

Wayland/XWayland, mobile, ChromeOS, BSD, 32-bit systems and Windows ARM are outside this release scope. macOS Intel/Linux ARM source builds may be possible but are not promised.

OS baselines follow [Qt 6.12 requirements](https://doc.qt.io/qt-6/supported-platforms.html); Python wheels and WebEngine can impose additional constraints. Linux binaries need a compatible distribution. The target is Ubuntu 24.04, not every Linux distribution.

The animated panel needs graphics compatible with Qt WebEngine/WebGL. Reduced motion freezes animation but still needs graphics support. 8 GB RAM is a starting recommendation, not a measured minimum. Allow space for the extracted runtime, up to 10 GiB of raw captures by default, compact evidence and permanent reports. Capture pauses below 512 MiB free. Model-server requirements are separate; no model is bundled. Internet is needed only for a remote model. A local model can operate offline.

## Installation and first use

Windows: extract the whole ZIP and open Side-eye.exe; keep _internal beside it. macOS: once a native build is available, extract its tar.gz and move Side-eye.app to Applications. Documents are in Contents/Resources. Linux: extract its tar.gz and run ./Side-eye inside the extracted directory. Run as your normal user. Builds are unsigned; macOS public distribution still needs signing/notarization. Do not disable system security globally.

Every launch starts inactive. No service or automatic startup entry is installed. Click the status pill or tray icon for controls. Without a tray, the controls window opens automatically. Closing controls usually hides them; Quit Side-eye exits.

1. Open Connection. Enter an OpenAI-compatible base URL ending in /v1, a vision model ID and an optional API key. Leave endpoint/model blank for capture-only use.
2. Save. This makes no network request. Blank key input keeps the stored key; Remove saved API key clears it.
3. Press Start Side-eye. This enables capture AND the configured model connection. On macOS, grant Screen Recording permission, reopen, then press Start again.
4. Stop Side-eye disables capture and cancels model work. Already transmitted information cannot be recalled. After detected lock/sleep/session interruptions, press Start again.

Connection → User guide & privacy opens this document. Data folder opens local storage. --preview and --render-preview use synthetic data without capture or model access.

Unavailable permissions or metadata stop capture. Linux lock checks rely on the desktop updating logind LockedHint. macOS uses native session notifications and window/session information. Both need native QA. A heartbeat also revokes consent after a long event-loop interruption. Always press Stop before sensitive activity.

## Privacy and network use

While active, Side-eye saves a JPEG every five seconds with timestamp, foreground application/title and time since keyboard/mouse activity. It does not record typed keys, microphone audio or browser history. Other visible windows can appear in a screenshot even when unfocused. Protected surfaces may appear black.

Default title exclusions are InPrivate and Incognito. Only the foreground title is checked. Exclusions do not hide sensitive windows elsewhere on screen and do not guarantee private browsing detection. Stop before opening passwords, private conversations, patient information or anything you do not want captured.

Captures, titles and reports are unencrypted on disk. API keys use Windows DPAPI, macOS Keychain or Linux Secret Service, with no plaintext fallback. Copying settings between computers/OSes does not migrate the key; enter it again. Existing Windows DPAPI keys remain readable.

When configured and active, the app can send sampled screenshots and activity context to your chosen model for pending days. It selects at most 64 representative JPEGs per day, bounded to 960 pixels on the longest side and 192 KiB each, with up to four images per batch. Metadata is aggregated into compact evidence. These limits reduce volume, not sensitivity. Provider retention/access policies are outside this app's control. Remote endpoints require HTTPS; plain HTTP is restricted to loopback. No built-in telemetry, advertising or automatic update download is added. UI assets are bundled offline.

## Retention, data location and removal

Days follow the local calendar. Pending analysis runs only while active, with persisted checkpoints and at most 34 model attempts per pending report per calendar day (including failures). Multiple pending reports can each use that budget. Finalized reports permit raw-data cleanup. Unfinished days are retained for up to seven calendar days; on an active run, older days receive metadata fallback reports and cleanup. Cleanup waits while stopped. Reports remain until deleted. The raw capture cap is not a total disk quota: evidence, reports, backups and runtime files also take space.

- Windows: %LOCALAPPDATA%\Side-eye
- macOS: ~/Library/Application Support/Side-eye
- Linux: $XDG_DATA_HOME/Side-eye, otherwise ~/.local/share/Side-eye. Relative XDG paths are ignored.

settings.json contains preferences and a protected token/keychain reference; activity.sqlite indexes pending captures; days/ holds captures/evidence; reports/ holds permanent JSON/HTML reports. --data-dir selects another folder. Avoid synced/shared folders for private captures.

To erase all app data: remove the saved API key in Connection and Save, Quit, then delete the selected data directory. Uninstalling the app alone does not erase data or the OS keychain entry. Backups/cloud copies need separate removal. To uninstall a portable build, quit and remove its extracted folder. Back up reports before upgrading; do not run two versions against the same data directory.

## Short use policy

Use Side-eye transparently for your own activity or with informed permission from everyone whose screen/data is captured. Do not use it for covert monitoring. You choose what may be sent to a model endpoint. Summaries are sampled and can be wrong; review them before relying on them. This preview makes no uptime, security-audit, recovery or regulated-use certification claim.

## Troubleshooting and feedback

Linux needs a genuine X11 login, not XWayland, plus working logind lock hints and XScreenSaver. Unknown window/lock state stops capture. Unlock your native keychain if API-key saving fails. On macOS, check Screen Recording permission and reopen. Without a system tray, use the controls window.

For bug reports, include app version, OS, processor, desktop/session type and the error. Do not attach API keys, private screenshots, databases, settings or reports. No public support address/service commitment is configured.

Third-party notices and editable source are included in licenses/ and source.zip. React Bits includes Commons Clause terms requiring review before commercial distribution. These documents do not create an application-source license. Public distribution still needs a chosen application license, native QA and appropriate signing.
