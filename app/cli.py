from __future__ import annotations

import logging
import sys

import qrcode
import uvicorn

from app.config import SettingsRepository
from app.logging_setup import LOG_FORMAT
from app.main import create_app
from app.network import build_pairing_url, discover_lan_ipv4
from app.server_settings import ServerSettings


def run() -> None:
    app_settings = SettingsRepository().load()
    settings = ServerSettings.from_app_settings(app_settings)
    logging.basicConfig(
        level=getattr(logging, settings.log_level, logging.INFO),
        format=LOG_FORMAT,
    )
    pairing_url = build_pairing_url(
        discover_lan_ipv4(),
        settings.port,
        settings.session_token,
    )

    print(f"\nPhoneKey Desktop {pairing_url}\n")
    qr = qrcode.QRCode(border=1)
    qr.add_data(pairing_url)
    qr.make(fit=True)
    qr.print_ascii(out=sys.stdout, invert=True)

    uvicorn.run(
        create_app(settings),
        host=settings.host,
        port=settings.port,
        log_level=settings.log_level.lower(),
        access_log=False,
        log_config=None,
        ws_max_size=settings.max_websocket_bytes,
        ws_ping_interval=20.0,
        ws_ping_timeout=20.0,
    )
