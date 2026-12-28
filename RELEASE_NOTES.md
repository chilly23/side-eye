# Side-eye 1.3.0 — Desktop portability preview

## Changes

- Shared application with native Windows, macOS and Linux X11 adapters.
- Native data folders and credential storage; existing Windows DPAPI keys remain readable.
- Permission/capability failures leave capture and model access off.
- Detected lock/session/sleep interruptions revoke consent; explicit Start resumes.
- Controls appear when no system tray is available.
- Host-native build script, desktop CI matrix, Unix archive support and included user/developer guides.
- Existing Windows 1.2.3 release retained separately; no personal capture data migrated or deleted.

## Validation and limits

Windows checks completed: 17 unit tests passed; the source app rendered a synthetic report and opened its native controls and bundled user guide. Capture stayed inactive and no model endpoint was used. Offscreen WebEngine emitted graphics-context warnings; the native-window smoke check completed successfully. The packaged Windows executable also rendered a synthetic report and exited successfully. This is a launch/render check, not a real capture or live-model test. macOS/Linux native launch, capture, permission prompts, keychain integration, lock and sleep checks remain pending. CI configuration is included but has not been executed remotely. This is not a claim of certified support for every OS.

No Wayland/mobile support. No public release upload, signing/notarization, independent security audit or multi-day soak test has been performed. See USER_GUIDE.md for requirements and privacy details, and CROSS_PLATFORM.md for the reference implementation.
