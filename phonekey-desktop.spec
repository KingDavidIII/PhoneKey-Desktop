from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

root = Path(SPECPATH)

hidden_imports = (
    collect_submodules("uvicorn")
    + collect_submodules("websockets")
    + ["pynput.keyboard._win32"]
)

analysis = Analysis(
    [str(root / "server.py")],
    pathex=[str(root)],
    binaries=[],
    datas=[
        (str(root / "app" / "static"), "app/static"),
        (str(root / "app" / "assets"), "app/assets"),
    ],
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=1,
)

pyz = PYZ(analysis.pure)

executable = EXE(
    pyz,
    analysis.scripts,
    [],
    exclude_binaries=True,
    name="PhoneKey",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(root / "app" / "assets" / "phonekey.ico"),
    version=str(root / "build-support" / "windows-version-info.generated.txt"),
)

bundle = COLLECT(
    executable,
    analysis.binaries,
    analysis.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="PhoneKey",
)
