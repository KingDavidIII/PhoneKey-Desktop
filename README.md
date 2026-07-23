# PhoneKey Desktop

[![Latest release](https://img.shields.io/github/v/release/KingDavidIII/PhoneKey-Desktop?style=flat-square)](https://github.com/KingDavidIII/PhoneKey-Desktop/releases/latest)
![Platform](https://img.shields.io/badge/platform-Windows-0078D4?style=flat-square)
![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=flat-square&logo=python&logoColor=white)

PhoneKey turns a smartphone into a secure wireless keyboard and bidirectional
text-clipboard companion for a Windows PC.

The desktop application runs a private local-network server, while the phone
connects through its browser or an installable Progressive Web App. No dedicated
mobile application or cloud relay is required.

<p align="center">
  <img
    src="docs/images/phonekey-desktop.png"
    alt="PhoneKey Desktop 5.1.0 application interface"
    width="100%"
  >
</p>

## Highlights

- Use a phone as a wireless keyboard for Windows.
- Send text from the phone clipboard to the PC.
- Retrieve text currently copied on the PC.
- Pair devices through a QR code and persistent pairing key.
- Run entirely across a trusted private network.
- Use the phone interface from a browser or install it as a PWA.
- Control the embedded server from a native Windows desktop interface.
- Start automatically, minimise to the system tray and remain active when closed.
- Install using a normal Windows installer or use the portable package.
- Run without installing Python or development dependencies.

## Mobile interface

<table>
  <tr>
    <td align="center" width="50%">
      <strong>Wireless keyboard</strong>
    </td>
    <td align="center" width="50%">
      <strong>Shared clipboard</strong>
    </td>
  </tr>
  <tr>
    <td align="center" valign="top">
      <img
        src="docs/images/phonekey-mobile-keyboard.png"
        alt="PhoneKey mobile keyboard interface"
        width="340"
      >
    </td>
    <td align="center" valign="top">
      <img
        src="docs/images/phonekey-mobile-clipboard.png"
        alt="PhoneKey mobile clipboard interface"
        width="340"
      >
    </td>
  </tr>
</table>

## Download

Download the latest tested Windows release from the
[PhoneKey releases page](https://github.com/KingDavidIII/PhoneKey-Desktop/releases/latest).

Release packages include:

```text
PhoneKeySetup-5.1.0-x64.exe
PhoneKey-Portable-5.1.0-x64.zip
SHA256SUMS.txt
```

Use `PhoneKeySetup-5.1.0-x64.exe` for a normal Windows installation.

Use `PhoneKey-Portable-5.1.0-x64.zip` to run PhoneKey without installing it.

The installer and portable package contain the embedded Python runtime and all
required dependencies. Ordinary users do not need Python, pip, Qt, FastAPI or
development tools.

## Getting started

1. Install PhoneKey or extract the portable package.
2. Open `PhoneKey.exe`.
3. Permit private-network access if Windows Firewall requests it.
4. Connect the phone and PC to the same trusted Wi-Fi network.
5. Scan the pairing QR code with the phone.
6. Select the Keyboard interface to type into the active PC window.
7. Select the Clipboard interface to exchange text between the devices.

## Clipboard workflow

PhoneKey uses explicit clipboard actions rather than continuously monitoring
clipboard contents.

From the phone interface:

- **Send to PC** writes the entered text to the Windows clipboard.
- **Get from PC** retrieves text currently copied on Windows.
- **Copy on phone** copies the text using the phone browser.
- **Clear** removes the text from the mobile clipboard panel.

Clipboard requests use the existing authenticated pairing key, enforce UTF-8
size limits and return no-store responses.

## Architecture

| Area | Implementation |
|---|---|
| Desktop interface | PySide6 / Qt |
| Embedded HTTP API | FastAPI and Uvicorn |
| Real-time communication | WebSockets |
| Windows keyboard input | `pynput` |
| Windows clipboard | Native Win32 clipboard adapter |
| Phone interface | HTML, CSS and JavaScript PWA |
| Desktop packaging | PyInstaller |
| Windows installer | Inno Setup |
| Automated release build | GitHub Actions |
| Quality checks | pytest, Ruff, mypy and compile checks |

## Why I built it

I wanted a fast and lightweight way to use a smartphone as a wireless keyboard
for a Windows PC without depending on a dedicated mobile application or cloud
service.

PhoneKey developed from that practical keyboard concept into a complete
local-network desktop companion with QR pairing, keyboard control, clipboard
sharing, a native Windows interface, automated testing and reproducible release
packages.

## Security and privacy

PhoneKey is intended for trusted private networks.

Pairing links grant keyboard and clipboard access to the receiving PC. Rotate
the pairing key immediately if a QR code, pairing URL or token is exposed.

Clipboard sharing is user initiated. Avoid transferring passwords, one-time
codes, recovery keys or other highly sensitive information.

Public release binaries are currently unsigned and may trigger Microsoft
SmartScreen warnings. Verify release checksums before running downloaded files.

## Local development

Development requires Windows 11 and Python 3.11.

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\setup.ps1
.\scripts\run.ps1
```

Run the quality checks:

```powershell
python -m pytest
python -m ruff check .
python -m mypy app tests
python -m compileall -q app tests server.py
```

Build a complete local Windows release after installing Inno Setup 6:

```powershell
.\scripts\build-release.ps1
```

The release workflow is defined in:

```text
.github/workflows/windows-release.yml
```

## Documentation

- [End-user installation guide](docs/END_USER_INSTALL.md)
- [Release process](docs/RELEASING.md)
- [Changelog](CHANGELOG.md)

## License

See [LICENSE](LICENSE) for the project licence.