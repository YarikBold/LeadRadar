import os

import psycopg
from psycopg.rows import dict_row


def connection_settings() -> dict:
    return {
        "host": os.getenv("POSTGRES_HOST", "db"),
        "port": int(os.getenv("POSTGRES_PORT", "5432")),
        "dbname": os.getenv("POSTGRES_DB", "leadradar"),
        "user": os.getenv("POSTGRES_USER", "leadradar"),
        "password": os.getenv("POSTGRES_PASSWORD", ""),
        "connect_timeout": 2,
    }


async def connect():
    return await psycopg.AsyncConnection.connect(
        **connection_settings(), autocommit=True, row_factory=dict_row
    )
