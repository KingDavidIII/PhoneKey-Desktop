# Creating a Windows release without installing Python locally

PhoneKey's release workflow builds the application on a GitHub-hosted Windows
computer. Your development PC therefore does not need Python, PyInstaller, Qt or
Inno Setup merely to create the public installer.

## One-time setup

1. Create a GitHub repository for PhoneKey.
2. Upload this project's files, including the hidden `.github` directory.
3. Commit and push the files to the repository's default branch.

## Build a test installer

1. Open the repository on GitHub.
2. Select **Actions**.
3. Open **Build Windows release**.
4. Select **Run workflow**.
5. When the workflow succeeds, open the run and download the artifact named
   `PhoneKey-Windows-5.0.6`.

The artifact contains:

- `PhoneKeySetup-5.0.6-x64.exe` — normal Windows installer
- `PhoneKey-Portable-5.0.6-x64.zip` — portable application bundle
- `SHA256SUMS.txt` — integrity hashes

## Publish a formal release

Create and push a tag matching the version in `app/__init__.py`:

```powershell
git tag v5.0.6
git push origin v5.0.6
```

The workflow creates a GitHub Release and attaches the installer, portable ZIP
and checksum file automatically.

## Distribution rule

Give ordinary users `PhoneKeySetup-5.0.6-x64.exe`. Do not ask them to download
this source repository, Python, pip, PyInstaller or Inno Setup.

## Code signing

An unsigned installer can trigger a Microsoft Defender SmartScreen warning.
Before commercial or wide public distribution, sign the setup executable and
application binaries with a trusted Windows code-signing certificate.
