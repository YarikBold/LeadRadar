"""Operational review decisions and contact provenance for the existing snapshot."""

from fastapi import HTTPException

from app.website.checker import UnsafeURL, parse_url

SCORING_LOCK = 880014651


def latest_review(kind, business, alias):
    return f"""
        LEFT JOIN LATERAL (
            SELECT decision, reason, source_url, created_at FROM lead_lipetsk_reviews
            WHERE business_id={business} AND kind='{kind}'
            ORDER BY created_at DESC, id DESC LIMIT 1
        ) {alias} ON true
    """


async def record_decision(connection, business_id, kind, review):
    async with connection.transaction():
        await connection.execute("SELECT pg_advisory_xact_lock(%s)", (SCORING_LOCK,))
        cursor = await connection.execute(
            "SELECT 1 FROM osm_lipetsk_objects WHERE id=%s AND id=canonical_id",
            (business_id,),
        )
        if not await cursor.fetchone():
            raise HTTPException(404, "organization_not_found")
        source = review.source_url
        if source:
            try:
                source = str(parse_url(source))
            except UnsafeURL as error:
                raise HTTPException(422, f"source_url_rejected:{error}") from None
        cursor = await connection.execute(
            """
            INSERT INTO lead_lipetsk_reviews (business_id, kind, decision, reason, source_url)
            VALUES (%s, %s, %s, %s, %s) RETURNING *
            """,
            (business_id, kind, review.decision, review.reason, source),
        )
        return await cursor.fetchone()


async def history(connection, business_id):
    cursor = await connection.execute(
        """
        SELECT snapshot_at, model_revision, score, score_breakdown, confidence,
               origin, calculated_at, recorded_at
        FROM lead_lipetsk_score_history WHERE business_id=%s
        ORDER BY snapshot_at DESC, model_revision DESC, recorded_at DESC LIMIT 100
        """,
        (business_id,),
    )
    scores = await cursor.fetchall()
    cursor = await connection.execute(
        """
        SELECT id, kind, decision, reason, source_url, created_at
        FROM lead_lipetsk_reviews WHERE business_id=%s
        ORDER BY created_at DESC, id DESC LIMIT 100
        """,
        (business_id,),
    )
    return {"scores": scores, "decisions": await cursor.fetchall()}
