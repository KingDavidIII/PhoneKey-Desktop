# Changelog


## 5.0.6

- Prevent the pairing address and action controls from overlapping the QR code.
- Add DPI-safe size policies and a dedicated QR container.
- Preserve sharp QR modules and a scanner-safe quiet zone.
- Correct all release metadata to version 5.0.6.
- Repair the Windows release workflow by using the valid `actions/checkout@v6`.
- Build and test through one isolated Python 3.11 environment in GitHub Actions.
- Verify installer, portable package and checksum outputs before publishing.

## 5.0.4

- Replace the ambiguous two-button Start/Stop control with one clearly labelled server power control.
- Add distinct blue Start and red Stop states with high-contrast text.
- Remove the global widget background rule that painted over child controls on Windows.
- Add DPI-safe minimum control heights to prevent clipped button and spin-box text.
- Improve disabled-state contrast, checkbox transparency and settings-panel spacing.

## 5.0.3

- Replace the fragile setup command wrapper with PowerShell 5.1-compatible error handling.
- Add a one-click `INSTALL_PHONEKEY.bat` build-and-install entry point.
- Verify both `PhoneKey.exe` and the PyInstaller `_internal` runtime before installation.
- Install the complete one-folder bundle through an atomic staging-and-rollback transaction.
- Add explicit Python compilation checks before tests and packaging.

## 5.0.2

- Add the explicit `httpx2` development dependency required by current Starlette `TestClient` releases.
- Make the Windows setup script fail fast when environment installation or dependency validation fails.
- Run `pip check` during local setup and GitHub Actions release builds.

## 5.0.0

- Added a no-Python end-user distribution model.
- Added a GitHub Actions Windows release pipeline.
- Added an Inno Setup per-user installer with uninstall support.
- Switched the PyInstaller release to a reliable one-folder bundle.
- Added portable ZIP packaging and SHA-256 checksum generation.
- Added Windows version metadata to `PhoneKey.exe`.
- Added release, installation and code-signing documentation.
- Removed source-build scripts that could be mistaken for end-user installers.

## 4.0.0

- Added a native Windows desktop application using PySide6.
- Embedded the FastAPI/Uvicorn server inside a managed background thread.
- Added system-tray controls and close-to-tray behaviour.
- Added persistent settings and pairing keys.
- Added pairing-key rotation, QR pairing, connection status and activity logs.
- Added optional Windows sign-in startup.
- Added single-instance protection.
- Added PyInstaller, local installation and uninstall scripts.
- Preserved the secure v3 WebSocket protocol and mobile PWA keyboard.
