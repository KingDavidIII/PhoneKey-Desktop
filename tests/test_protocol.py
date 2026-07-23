from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.protocol import ClipboardWriteRequest, KeyboardCommand


def command(**overrides: object) -> KeyboardCommand:
    payload: dict[str, object] = {
        "version": 1,
        "type": "keyboard.input",
        "request_id": 1,
        "action": "key",
        "key": "enter",
        "modifiers": [],
    }
    payload.update(overrides)
    return KeyboardCommand.model_validate(payload)


def test_named_key_is_accepted() -> None:
    assert command(key="f12").key == "f12"


def test_single_character_shortcut_is_accepted() -> None:
    result = command(action="key", key="c", modifiers=["ctrl"])
    assert result.modifiers == ["ctrl"]


def test_unknown_named_key_is_rejected() -> None:
    with pytest.raises(ValidationError):
        command(key="launch_missiles")


def test_duplicate_modifiers_are_rejected() -> None:
    with pytest.raises(ValidationError):
        command(modifiers=["ctrl", "ctrl"])


def test_multi_character_text_cannot_have_modifiers() -> None:
    with pytest.raises(ValidationError):
        command(action="type", key="hello", modifiers=["ctrl"])


def test_clipboard_request_rejects_extra_fields() -> None:
    with pytest.raises(ValidationError):
        ClipboardWriteRequest.model_validate(
            {
                "text": "PhoneKey",
                "unexpected": True,
            }
        )


def test_clipboard_request_requires_strict_text() -> None:
    with pytest.raises(ValidationError):
        ClipboardWriteRequest.model_validate({"text": 123})
