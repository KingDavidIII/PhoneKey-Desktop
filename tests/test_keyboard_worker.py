from __future__ import annotations

from dataclasses import dataclass, field

import pytest

from app.protocol import KeyboardCommand
from app.services.keyboard import KeyboardWorker


@dataclass
class FakeBackend:
    commands: list[KeyboardCommand] = field(default_factory=list)

    def execute(self, command: KeyboardCommand) -> None:
        self.commands.append(command)


@pytest.mark.asyncio
async def test_worker_serialises_a_command() -> None:
    backend = FakeBackend()
    worker = KeyboardWorker(backend_factory=lambda: backend)
    worker.start()

    command = KeyboardCommand.model_validate(
        {
            "version": 1,
            "type": "keyboard.input",
            "request_id": 7,
            "action": "type",
            "key": "hello",
            "modifiers": [],
        }
    )

    await worker.execute(command)
    await worker.close()

    assert backend.commands == [command]
