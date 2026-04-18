from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass
class Settings:
    bot_token: str
    db_path: str
    admin_ids: set[int]
    poll_interval_sec: int
    cryptobot_token: str


def _parse_admin_ids(raw: str | None) -> set[int]:
    if not raw:
        return set()
    result: set[int] = set()
    for chunk in raw.split(','):
        chunk = chunk.strip()
        if not chunk:
            continue
        try:
            result.add(int(chunk))
        except ValueError:
            continue
    return result


def load_settings() -> Settings:
    env_path = Path(__file__).resolve().parent.parent / '.env'
    load_dotenv(dotenv_path=env_path, override=True)
    bot_token = (
        os.getenv('BOT_TOKEN', '').strip()
        or os.getenv('_TOKEN', '').strip()
        or os.getenv('\ufeffBOT_TOKEN', '').strip()
        or os.getenv('\ufeff_TOKEN', '').strip()
    )
    if not bot_token:
        raise ValueError(
            "BOT_TOKEN is not set. Set it in .env (BOT_TOKEN=...) or provide BOT_TOKEN env var before launch."
        )

    db_path = os.getenv('DB_PATH', 'skadi.db').strip() or 'skadi.db'
    admin_ids = _parse_admin_ids(os.getenv('ADMIN_IDS'))
    poll_interval_sec = int(os.getenv('POLL_INTERVAL_SEC', '3'))
    cryptobot_token = os.getenv('CRYPTOBOT_TOKEN', '').strip()

    return Settings(
        bot_token=bot_token,
        db_path=db_path,
        admin_ids=admin_ids,
        poll_interval_sec=poll_interval_sec,
        cryptobot_token=cryptobot_token,
    )
