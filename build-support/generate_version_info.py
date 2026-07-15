from __future__ import annotations

import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
VERSION_SOURCE = ROOT / "app" / "__init__.py"
OUTPUT = ROOT / "build-support" / "windows-version-info.generated.txt"


def read_version() -> str:
    source = VERSION_SOURCE.read_text(encoding="utf-8")
    match = re.search(r'^__version__\s*=\s*["\']([^"\']+)["\']', source, re.MULTILINE)
    if match is None:
        raise RuntimeError(f"Unable to read __version__ from {VERSION_SOURCE}")
    return match.group(1)


def numeric_version(version: str) -> tuple[int, int, int, int]:
    parts = version.split(".")
    if len(parts) != 3 or not all(part.isdigit() for part in parts):
        raise RuntimeError(
            "Windows releases require a numeric semantic version such as 5.0.0."
        )
    major, minor, patch = (int(part) for part in parts)
    return major, minor, patch, 0


def render(version: str) -> str:
    numeric = numeric_version(version)
    tuple_text = ", ".join(str(part) for part in numeric)
    template = """VSVersionInfo(
  ffi=FixedFileInfo(
    filevers=({tuple_text}),
    prodvers=({tuple_text}),
    mask=0x3F,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable(
        u'040904B0',
        [
          StringStruct(u'CompanyName', u'King David Labs'),
          StringStruct(u'FileDescription', u'PhoneKey Desktop'),
          StringStruct(u'FileVersion', u'{version}.0'),
          StringStruct(u'InternalName', u'PhoneKey'),
          StringStruct(u'LegalCopyright', u'Copyright (c) 2026 King David Labs'),
          StringStruct(u'OriginalFilename', u'PhoneKey.exe'),
          StringStruct(u'ProductName', u'PhoneKey Desktop'),
          StringStruct(u'ProductVersion', u'{version}')
        ]
      )
    ]),
    VarFileInfo([VarStruct(u'Translation', [1033, 1200])])
  ]
)
"""
    return template.format(tuple_text=tuple_text, version=version)


def main() -> None:
    version = read_version()
    OUTPUT.write_text(render(version), encoding="utf-8")
    print(OUTPUT)


if __name__ == "__main__":
    main()
