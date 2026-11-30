"""Store snapshot phone aggregates and prepare durable CRM leads."""

from alembic import op

revision = "0002_lipetsk_quality_crm"
down_revision = "0001_lipetsk_snapshot"


def upgrade():
    op.execute("ALTER TABLE osm_lipetsk_snapshot ADD COLUMN phone_quality jsonb")
    op.execute("""
        CREATE TABLE crm_lipetsk_leads (
            business_id uuid PRIMARY KEY,
            website_status text NOT NULL CHECK (
                website_status IN ('NOT_TAGGED_IN_OSM', 'TAGGED_IN_OSM')
            ),
            verification_status text NOT NULL DEFAULT 'UNCHECKED' CHECK (
                verification_status IN ('UNCHECKED', 'SITE_FOUND', 'NOT_DISCOVERED',
                                        'NEEDS_REVIEW', 'MANUAL_NO_SITE', 'CONFLICT')
            ),
            contact_status text NOT NULL DEFAULT 'NOT_CONTACTED' CHECK (
                contact_status IN ('NOT_CONTACTED', 'ATTEMPTED', 'REACHED', 'DO_NOT_CONTACT')
            ),
            lead_score smallint CHECK (lead_score BETWEEN 0 AND 100),
            crm_status text NOT NULL DEFAULT 'NEW' CHECK (
                crm_status IN ('NEW', 'NEEDS_REVIEW', 'QUALIFIED', 'IN_PROGRESS',
                               'CONTACTED', 'NEGOTIATING', 'CLIENT', 'DISMISSED', 'SUPPRESSED')
            ),
            notes text NOT NULL DEFAULT '',
            last_checked_at timestamptz
        )
    """)
    op.execute("CREATE INDEX crm_lipetsk_status_idx ON crm_lipetsk_leads (crm_status)")


def downgrade():
    op.execute("DROP TABLE crm_lipetsk_leads")
    op.execute("ALTER TABLE osm_lipetsk_snapshot DROP COLUMN phone_quality")
