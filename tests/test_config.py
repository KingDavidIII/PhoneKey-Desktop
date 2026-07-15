from __future__ import annotations

from app.config import AppSettings, SettingsRepository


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
