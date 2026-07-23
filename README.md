# PhoneKey Desktop v5.1.0

PhoneKey turns a phone into a secure wireless keyboard and clipboard companion for a Windows
PC. The PC side is a native desktop application; the phone uses a browser-based
interface or installs it as a PWA.

## For ordinary Windows users

Install using:

```text
PhoneKeySetup-5.1.0-x64.exe
```

The installer contains PhoneKey, the embedded Python runtime and every required
dependency. Users do **not** install Python, pip, Qt, FastAPI or any development
tools.

Why I Built It:

I wanted a fast, lightweight way to use a smartphone as a wireless keyboard for a Windows PC without requiring a dedicated mobile application or cloud services. PhoneKey Desktop keeps everything on your local network, making setup simple while reducing unnecessary dependencies.

After installation:

1. Open PhoneKey from the Start Menu.
2. Permit private-network access if Windows Firewall asks.
3. Ensure the phone and PC use the same trusted Wi-Fi network.
4. Scan the displayed QR code.
5. Use the Keyboard interface to type into the selected PC window.
6. Use the Clipboard interface to send or retrieve text between the devices.

## Desktop features

- Native Windows interface built with Qt/PySide6
- Embedded FastAPI and WebSocket server
- QR-code pairing and persistent pairing key
- Connected-device status and activity logs
- Start/stop controls and system-tray operation
- Optional launch at Windows sign-in
- Automatic server startup
- Single-instance protection
- Per-device rate limiting and strict command validation
- PWA phone keyboard with reconnect handling
- Bidirectional phone-to-PC text clipboard sharing
- Authenticated clipboard API using the existing pairing key
- UTF-8 clipboard limits, privacy guidance and no-store responses

## Creating the installer without Python on your PC

The repository includes a GitHub Actions workflow that runs on a hosted Windows
machine and generates the installer automatically:

```text
.github/workflows/windows-release.yml
```

See [`docs/RELEASING.md`](docs/RELEASING.md) for the exact steps. The workflow
creates:

```text
PhoneKeySetup-5.1.0-x64.exe
PhoneKey-Portable-5.1.0-x64.zip
SHA256SUMS.txt
```

## One-click build and installation on the developer PC

Double-click:

```text
INSTALL_PHONEKEY.bat
```

The script creates or repairs the Python 3.11 build environment, installs and
validates dependencies, runs compilation checks and tests, builds the complete
PyInstaller bundle, installs it under `%LOCALAPPDATA%\Programs\PhoneKey`, creates
Desktop and Start Menu shortcuts, and launches PhoneKey. Installation uses a
staging directory and rollback so a failed upgrade does not destroy an existing
working installation.

This source-building step requires Python only on the developer computer. Normal
users receive `PhoneKeySetup-5.1.0-x64.exe` and do not install Python.

## Local development

Local development still requires Windows 11 and Python 3.11:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\setup.ps1
.\scripts\run.ps1
```

Build a local release after installing Inno Setup 6:

```powershell
.\scripts\build-release.ps1
```

## Security

Use PhoneKey only on a trusted private network. Pairing links grant keyboard and
clipboard access to the receiving device, so rotate the pairing key if a link is exposed.
Avoid transferring passwords, one-time codes or other sensitive clipboard content.
Before broad public distribution, sign the Windows binaries with a trusted
code-signing certificate to reduce SmartScreen warnings.
