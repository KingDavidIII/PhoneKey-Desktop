from __future__ import annotations

import re
import tomllib
from pathlib import Path

from app import __version__

ROOT = Path(__file__).resolve().parents[1]


def test_project_version_has_single_source_of_truth() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert project["project"]["version"] == __version__


def test_installer_default_version_matches_application() -> None:
    installer = (ROOT / "installer" / "PhoneKey.iss").read_text(encoding="utf-8")
    match = re.search(r'#define MyAppVersion "([^"]+)"', installer)
    assert match is not None
    assert match.group(1) == __version__


def test_installer_uses_per_user_installation() -> None:
    installer = (ROOT / "installer" / "PhoneKey.iss").read_text(encoding="utf-8")
    assert "DefaultDirName={localappdata}\\Programs\\PhoneKey" in installer
    assert "PrivilegesRequired=lowest" in installer
    assert 'Source: "..\\dist\\PhoneKey\\*"' in installer


def test_pyinstaller_build_is_one_folder() -> None:
    spec = (ROOT / "phonekey-desktop.spec").read_text(encoding="utf-8")
    assert "exclude_binaries=True" in spec
    assert "COLLECT(" in spec
    assert 'name="PhoneKey"' in spec


def test_windows_release_workflow_is_present() -> None:
    workflow = ROOT / ".github" / "workflows" / "windows-release.yml"
    source = workflow.read_text(encoding="utf-8")
    assert "runs-on: windows-latest" in source
    assert "actions/upload-artifact@v7" in source
    assert "softprops/action-gh-release@v3" in source
    assert "PhoneKeySetup-*.exe" in source


def test_local_installer_copies_complete_one_folder_bundle() -> None:
    installer = (ROOT / "scripts" / "install.ps1").read_text(encoding="utf-8")
    assert "dist\\PhoneKey" in installer
    assert 'Join-Path $Bundle "*"' in installer
    assert "Destination $StagingDirectory" in installer
    assert "dist\\PhoneKey.exe" not in installer


def test_setup_script_uses_safe_powershell_error_formatting() -> None:
    setup = (ROOT / "scripts" / "setup.ps1").read_text(encoding="utf-8")
    assert "$LASTEXITCODE:" not in setup
    assert '"{0} Exit code: {1}. Command: {2}" -f' in setup


def test_one_click_installer_is_present() -> None:
    batch = (ROOT / "INSTALL_PHONEKEY.bat").read_text(encoding="utf-8")
    orchestrator = (ROOT / "scripts" / "build-and-install.ps1").read_text(encoding="utf-8")
    assert "build-and-install.ps1" in batch
    assert "setup.ps1" in orchestrator
    assert "build.ps1" in orchestrator
    assert "install.ps1" in orchestrator


def test_local_installer_verifies_bundled_runtime() -> None:
    installer = (ROOT / "scripts" / "install.ps1").read_text(encoding="utf-8")
    assert 'SourceRuntimeDirectory = Join-Path $Bundle "_internal"' in installer
    assert 'StagedRuntimeDirectory = Join-Path $StagingDirectory "_internal"' in installer
    assert "PhoneKey.installing." in installer
    assert "PhoneKey.backup." in installer


def test_desktop_ui_has_dpi_safe_unambiguous_server_control() -> None:
    source = (ROOT / "app" / "desktop" / "main_window.py").read_text(encoding="utf-8")
    assert 'self.server_button = QPushButton("Start PhoneKey server")' in source
    assert "self.start_button" not in source
    assert "self.stop_button" not in source
    assert "QWidget#appRoot" in source
    assert "QMainWindow, QWidget" not in source
    assert 'QPushButton#serverActionButton[mode="start"]' in source
    assert 'QPushButton#serverActionButton[mode="stop"]' in source


def test_current_release_documentation_matches_application() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    installation = (ROOT / "docs" / "END_USER_INSTALL.md").read_text(encoding="utf-8")
    release_guide = (ROOT / "docs" / "RELEASING.md").read_text(encoding="utf-8")
    source_notice = (ROOT / "SOURCE_PACKAGE_NOTICE.txt").read_text(encoding="utf-8")

    assert readme.startswith(f"# PhoneKey Desktop v{__version__}")
    assert f"PhoneKeySetup-{__version__}-x64.exe" in readme
    assert f"PhoneKeySetup-{__version__}-x64.exe" in installation
    assert f"git tag v{__version__}" in release_guide
    assert f"PHONEKEY DESKTOP {__version__}" in source_notice


def test_current_readme_documents_clipboard_feature() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")

    assert "Bidirectional phone-to-PC text clipboard" in readme
    assert "existing pairing key" in readme
    assert "sensitive clipboard content" in readme
