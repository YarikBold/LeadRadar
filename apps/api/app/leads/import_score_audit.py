"""Import the original Fit Score from a closed LeadRadar Excel audit for its exact snapshot."""

import argparse
import asyncio
import re
from datetime import UTC, datetime

from openpyxl import load_workbook
from psycopg.types.json import Jsonb

from app.database import connect
from app.osm.repository import snapshot_state

OSM_URL = re.compile(
    r"https://www\.openstreetmap\.org/(node|way|relation)/([1-9][0-9]*)"
)


def read_workbook(path):
    book = load_workbook(path, read_only=True, data_only=True)
    try:
        stamp = datetime.strptime(book["Итоги"]["C2"].value, "%Y-%m-%d %H:%M:%S UTC")
        rows = book["26 лидов"].values
        header = next(rows)
        indexes = [
            header.index(field)
            for field in ("Организация", "Адрес", "Было", "Карточка OSM")
        ]
        entries = []
        identities = set()
        for row in rows:
            name, address, score, source = (row[i] for i in indexes)
            identity = OSM_URL.fullmatch(source or "")
            if not identity or type(score) is not int or not 0 <= score <= 100:
                raise ValueError("Invalid OSM identity or score in the audit")
            kind, osm_id = identity.groups()
            if (kind, osm_id) in identities:
                raise ValueError("Repeated OSM identity in the audit")
            identities.add((kind, osm_id))
            entries.append(
                {
                    "kind": kind,
                    "osm_id": int(osm_id),
                    "name": name,
                    "address": address,
                    "score": score,
                }
            )
        return stamp.replace(tzinfo=UTC), entries
    finally:
        book.close()


async def restore(stamp, entries):
    async with await connect() as connection, connection.transaction():
        snapshot = await snapshot_state(connection)
        if not snapshot or snapshot["osm_timestamp"] != stamp:
            raise ValueError("The workbook and the current OSM snapshot must match")
        cursor = await connection.execute(
            """
            SELECT b.id AS business_id, expected.score
            FROM jsonb_to_recordset(%s) AS expected(kind text, osm_id bigint, name text, address text, score smallint)
            JOIN osm_lipetsk_objects b ON b.osm_type=expected.kind AND b.osm_id=expected.osm_id
                AND b.name=expected.name AND b.address IS NOT DISTINCT FROM expected.address
                AND b.id=b.canonical_id AND b.fetched_at=%s
            """,
            (Jsonb(entries), snapshot["refreshed_at"]),
        )
        found = await cursor.fetchall()
        if len(found) != len(entries):
            raise ValueError(
                "Some workbook identities do not match the canonical snapshot"
            )
        async with connection.cursor() as cursor:
            await cursor.executemany(
                """
                INSERT INTO lead_lipetsk_score_history
                    (business_id, snapshot_at, scoring_key, model_revision, score, origin)
                VALUES (%s, %s, 'audit-v1', 1, %s, 'EXCEL_AUDIT')
                ON CONFLICT DO NOTHING
                """,
                [
                    (row["business_id"], snapshot["refreshed_at"], row["score"])
                    for row in found
                ],
            )
        return len(found)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook")
    print(
        f"Проверено оценок из аудита: {asyncio.run(restore(*read_workbook(parser.parse_args().workbook)))}"
    )
