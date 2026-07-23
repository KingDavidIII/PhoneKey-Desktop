from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Modifier = Literal["shift", "ctrl", "alt"]
Action = Literal["type", "key"]

SUPPORTED_NAMED_KEYS = frozenset(
    {
        "backspace",
        "enter",
        "space",
        "tab",
        "esc",
        "escape",
        "caps_lock",
        "delete",
        "insert",
        "home",
        "end",
        "page_up",
        "page_down",
        "left",
        "right",
        "up",
        "down",
        "win",
        *(f"f{number}" for number in range(1, 13)),
    }
)


class KeyboardCommand(BaseModel):
    """Validated command accepted from the phone client."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    version: Literal[1]
    type: Literal["keyboard.input"]
    request_id: int = Field(ge=0)
    action: Action
    key: str = Field(min_length=1, max_length=65_536)
    modifiers: list[Modifier] = Field(default_factory=list, max_length=3)

    @field_validator("modifiers")
    @classmethod
    def modifiers_must_be_unique(cls, value: list[Modifier]) -> list[Modifier]:
        if len(value) != len(set(value)):
            raise ValueError("Modifier keys must not be repeated.")
        return value

    @model_validator(mode="after")
    def validate_action_payload(self) -> KeyboardCommand:
        if self.action == "key":
            if len(self.key) != 1 and self.key not in SUPPORTED_NAMED_KEYS:
                raise ValueError(f"Unsupported key: {self.key!r}.")
            return self

        if len(self.key) > 1 and self.modifiers:
            raise ValueError("Modifiers cannot be applied to a multi-character text payload.")
        return self


class ClipboardWriteRequest(BaseModel):
    """Authenticated text written to the Windows clipboard."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        strict=True,
    )

    text: str
