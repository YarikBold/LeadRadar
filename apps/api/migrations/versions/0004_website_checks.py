"""Track website observations without modifying source records."""

from alembic import op

revision = "0004_website_checks"
down_revision = "0003_lipetsk_lead_ranking"


def upgrade():
    op.execute("""
        CREATE TABLE lead_lipetsk_website_checks (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            business_id uuid NOT NULL,
            method text NOT NULL CHECK (method IN ('OSM', 'PUBLIC_SEARCH', 'OPERATOR')),
            source_url text,
            candidate_url text,
            final_url text,
            site_kind text NOT NULL,
            access_status text NOT NULL,
            http_status integer,
            evidence jsonb NOT NULL,
            checked_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("""
        CREATE INDEX lead_lipetsk_website_check_history_idx
        ON lead_lipetsk_website_checks (business_id, checked_at DESC)
    """)


def downgrade():
    op.execute("DROP TABLE lead_lipetsk_website_checks")
