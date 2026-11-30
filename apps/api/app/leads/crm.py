from uuid import UUID

from app.leads.schemas import CRMUpdate, WebsiteReview

EDITABLE = (
    "crm_status",
    "priority",
    "notes",
    "favorite",
    "last_contacted_at",
    "rejection_reason",
)


async def crm_detail(connection, business_id: UUID):
    cursor = await connection.execute(
        "SELECT * FROM crm_lipetsk_leads WHERE business_id=%s", (business_id,)
    )
    lead = await cursor.fetchone()
    if not lead:
        return None
    cursor = await connection.execute(
        """
        SELECT id, user_id, action, description, created_at
        FROM lead_lipetsk_activities WHERE lead_id=%s
        ORDER BY created_at DESC, id LIMIT 200
    """,
        (lead["id"],),
    )
    return {**lead, "activity": await cursor.fetchall()}


async def list_crm(connection):
    cursor = await connection.execute("""
        SELECT c.business_id, c.crm_status, c.priority, c.favorite,
               c.verification_status, c.last_contacted_at, c.updated_at, b.name, b.category
        FROM crm_lipetsk_leads c
        LEFT JOIN osm_lipetsk_objects b ON b.id=c.business_id
        ORDER BY c.favorite DESC, c.updated_at DESC, c.business_id
    """)
    return await cursor.fetchall()


async def claim_lead(connection, business_id):
    created = await connection.execute(
        """
        INSERT INTO crm_lipetsk_leads (business_id, website_status)
        SELECT id, website_status FROM osm_lipetsk_objects WHERE id=%s AND id=canonical_id
        ON CONFLICT (business_id) DO NOTHING RETURNING id
    """,
        (business_id,),
    )
    entry = await created.fetchone()
    if entry:
        await log_activity(
            connection, entry["id"], "CREATED", "Карточка добавлена в CRM"
        )
    cursor = await connection.execute(
        "SELECT * FROM crm_lipetsk_leads WHERE business_id=%s FOR UPDATE",
        (business_id,),
    )
    return await cursor.fetchone()


async def log_activity(connection, lead_id, action, description):
    await connection.execute(
        """
        INSERT INTO lead_lipetsk_activities (lead_id, action, description)
        VALUES (%s, %s, %s)
    """,
        (lead_id, action, description),
    )


async def update_crm(connection, business_id: UUID, update: CRMUpdate):
    async with connection.transaction():
        lead = await claim_lead(connection, business_id)
        if not lead:
            return None
        values = update.model_dump(exclude_unset=True)
        changed = [
            key for key in EDITABLE if key in values and values[key] != lead[key]
        ]
        if changed:
            assignments = ", ".join(f"{key}=%({key})s" for key in changed)
            await connection.execute(
                f"UPDATE crm_lipetsk_leads SET {assignments}, updated_at=now() WHERE id=%(id)s",
                values | {"id": lead["id"]},
            )
            for key in changed:
                description = (
                    f"{lead[key]} → {values[key]}"
                    if key in {"crm_status", "priority", "favorite"}
                    else f"Изменено поле {key}"
                )
                await log_activity(connection, lead["id"], key.upper(), description)
        return await crm_detail(connection, business_id)


async def record_review(connection, business_id: UUID, review: WebsiteReview):
    async with connection.transaction():
        lead = await claim_lead(connection, business_id)
        if not lead:
            return None
        await connection.execute(
            """
            UPDATE crm_lipetsk_leads SET verification_status=%s,
                last_checked_at=now(), updated_at=now() WHERE id=%s
        """,
            (review.status, lead["id"]),
        )
        await log_activity(
            connection,
            lead["id"],
            "WEBSITE_REVIEW",
            f"{review.status} · {review.reason}",
        )
        return await crm_detail(connection, business_id)
