"""Add qualifications, exportable contact values and operator history."""

from alembic import op

revision = "0003_lipetsk_lead_ranking"
down_revision = "0002_lipetsk_quality_crm"


def upgrade():
    op.execute("""
        CREATE TABLE lead_lipetsk_qualifications (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            business_id uuid NOT NULL UNIQUE,
            qualification_type text NOT NULL CHECK (qualification_type IN
                ('COMMERCIAL', 'NON_COMMERCIAL', 'PUBLIC_INSTITUTION', 'UNCERTAIN')),
            score smallint NOT NULL CHECK (score BETWEEN 0 AND 100),
            score_breakdown jsonb NOT NULL,
            confidence text NOT NULL CHECK (confidence IN ('LOW', 'MEDIUM', 'HIGH')),
            calculated_at timestamptz NOT NULL,
            snapshot_at timestamptz NOT NULL,
            scoring_key text NOT NULL
        )
    """)
    op.execute("""
        CREATE INDEX lead_lipetsk_scoring_key_idx
        ON lead_lipetsk_qualifications (snapshot_at, scoring_key)
    """)
    op.execute("""
        ALTER TABLE crm_lipetsk_leads
            DROP CONSTRAINT crm_lipetsk_leads_crm_status_check,
            ADD COLUMN id uuid NOT NULL DEFAULT gen_random_uuid() UNIQUE,
            ADD COLUMN priority text NOT NULL DEFAULT 'NORMAL'
                CHECK (priority IN ('LOW', 'NORMAL', 'HIGH', 'URGENT')),
            ADD COLUMN favorite boolean NOT NULL DEFAULT false,
            ADD COLUMN last_contacted_at timestamptz,
            ADD COLUMN rejection_reason text,
            ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(),
            ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now()
    """)
    op.execute("""
        UPDATE crm_lipetsk_leads SET crm_status = CASE crm_status
            WHEN 'NEEDS_REVIEW' THEN 'REVIEW' WHEN 'QUALIFIED' THEN 'HIGH_PRIORITY'
            WHEN 'NEGOTIATING' THEN 'NEGOTIATION' WHEN 'DISMISSED' THEN 'REJECTED'
            WHEN 'SUPPRESSED' THEN 'DO_NOT_CONTACT' ELSE crm_status END
    """)
    op.execute("""
        ALTER TABLE crm_lipetsk_leads ADD CONSTRAINT crm_lipetsk_leads_crm_status_check
        CHECK (crm_status IN ('NEW', 'REVIEW', 'HIGH_PRIORITY', 'IN_PROGRESS', 'CONTACTED',
                              'NEGOTIATION', 'CLIENT', 'REJECTED', 'DO_NOT_CONTACT'))
    """)
    op.execute("""
        CREATE TABLE lead_lipetsk_activities (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            lead_id uuid NOT NULL REFERENCES crm_lipetsk_leads(id),
            user_id uuid,
            action text NOT NULL,
            description text NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("""
        CREATE INDEX lead_lipetsk_activity_idx ON lead_lipetsk_activities (lead_id, created_at DESC)
    """)
    op.execute("""
        CREATE TABLE lead_lipetsk_phones (
            business_id uuid PRIMARY KEY,
            snapshot_at timestamptz NOT NULL,
            phone text NOT NULL,
            osm_type text NOT NULL CHECK (osm_type IN ('node', 'way', 'relation')),
            osm_id bigint NOT NULL CHECK (osm_id > 0),
            collected_at timestamptz NOT NULL DEFAULT now()
        )
    """)


def downgrade():
    op.execute(
        "DROP TABLE lead_lipetsk_phones, lead_lipetsk_activities, lead_lipetsk_qualifications"
    )
    op.execute(
        "ALTER TABLE crm_lipetsk_leads DROP CONSTRAINT crm_lipetsk_leads_crm_status_check"
    )
    op.execute("""
        UPDATE crm_lipetsk_leads SET crm_status = CASE crm_status
            WHEN 'REVIEW' THEN 'NEEDS_REVIEW' WHEN 'HIGH_PRIORITY' THEN 'QUALIFIED'
            WHEN 'NEGOTIATION' THEN 'NEGOTIATING' WHEN 'REJECTED' THEN 'DISMISSED'
            WHEN 'DO_NOT_CONTACT' THEN 'SUPPRESSED' ELSE crm_status END
    """)
    op.execute("""
        ALTER TABLE crm_lipetsk_leads
            ADD CONSTRAINT crm_lipetsk_leads_crm_status_check
                CHECK (crm_status IN ('NEW', 'NEEDS_REVIEW', 'QUALIFIED', 'IN_PROGRESS',
                                      'CONTACTED', 'NEGOTIATING', 'CLIENT', 'DISMISSED', 'SUPPRESSED')),
            DROP COLUMN id, DROP COLUMN priority, DROP COLUMN favorite,
            DROP COLUMN last_contacted_at, DROP COLUMN rejection_reason,
            DROP COLUMN created_at, DROP COLUMN updated_at
    """)
