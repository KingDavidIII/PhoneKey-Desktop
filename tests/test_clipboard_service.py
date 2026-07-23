from __future__ import annotations

import pytest

from app.services.clipboard import (
    ClipboardContainsNull,
    ClipboardPayloadTooLarge,
    ClipboardService,
)


class FakeClipboardBackend:
    def __init__(
        self,
        text: str = "",
    ) -> None:
        self.text = text
        self.write_calls: list[str] = []
        self.close_calls = 0

    def read_text(self) -> str:
        return self.text

    def write_text(
        self,
        value: str,
    ) -> None:
        self.write_calls.append(value)
        self.text = value

    def close(self) -> None:
        self.close_calls += 1


async def test_write_updates_backend_and_returns_snapshot() -> None:
    backend = FakeClipboardBackend()
    service = ClipboardService(
        backend,
        max_bytes=256,
    )

    snapshot = await service.write("PhoneKey")

    assert backend.write_calls == ["PhoneKey"]
    assert snapshot.text == "PhoneKey"
    assert snapshot.utf8_bytes == 8


async def test_read_measures_utf8_bytes() -> None:
    service = ClipboardService(
        FakeClipboardBackend("\U0001f976"),
        max_bytes=4,
    )

    snapshot = await service.read()

    assert snapshot.text == "\U0001f976"
    assert snapshot.utf8_bytes == 4


async def test_oversized_write_is_rejected_before_backend() -> None:
    backend = FakeClipboardBackend()
    service = ClipboardService(
        backend,
        max_bytes=3,
    )

    with pytest.raises(ClipboardPayloadTooLarge) as error:
        await service.write("\U0001f976")

    assert error.value.actual_bytes == 4
    assert error.value.maximum_bytes == 3
    assert backend.write_calls == []


async def test_oversized_read_is_rejected() -> None:
    service = ClipboardService(
        FakeClipboardBackend("four"),
        max_bytes=3,
    )

    with pytest.raises(ClipboardPayloadTooLarge):
        await service.read()


@pytest.mark.parametrize(
    "text",
    ["before\0after", "\0"],
)
def test_nul_characters_are_rejected(
    text: str,
) -> None:
    service = ClipboardService(
        FakeClipboardBackend(),
        max_bytes=256,
    )

    with pytest.raises(ClipboardContainsNull):
        service.validate(text)


async def test_close_is_idempotent_and_blocks_operations() -> None:
    backend = FakeClipboardBackend()
    service = ClipboardService(
        backend,
        max_bytes=256,
    )

    await service.close()
    await service.close()

    assert backend.close_calls == 1

    with pytest.raises(
        RuntimeError,
        match="already stopped",
    ):
        await service.read()
