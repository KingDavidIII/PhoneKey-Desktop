from __future__ import annotations

import pytest

from app.config import (
    AppSettings,
    ConfigurationError,
    SettingsRepository,
)


def test_repository_round_trip(tmp_path) -> None:
    repository = SettingsRepository(tmp_path / "settings.json")
    original = AppSettings(port=9000, auto_start_server=False)
    repository.save(original)

    loaded = repository.load()

    assert loaded.port == 9000
    assert loaded.auto_start_server is False
    assert loaded.session_token == original.session_token


def test_pairing_key_rotation_changes_key() -> None:
    settings = AppSettings()
    previous = settings.session_token

    settings.rotate_pairing_key()

    assert settings.session_token != previous
    assert len(settings.session_token) >= 32


def test_clipboard_settings_round_trip(
    tmp_path,
) -> None:
    repository = SettingsRepository(tmp_path / "settings.json")
    original = AppSettings(
        clipboard_enabled=False,
        max_clipboard_bytes=131_072,
    )

    repository.save(original)
    loaded = repository.load()

    assert loaded.clipboard_enabled is False
    assert loaded.max_clipboard_bytes == 131_072


@pytest.mark.parametrize(
    "limit",
    [0, 1_023, 4_194_305],
)
def test_invalid_clipboard_limit_is_rejected(
    limit: int,
) -> None:
    with pytest.raises(ConfigurationError):
        AppSettings(max_clipboard_bytes=limit)
