"""Preserve score revisions and keep verification decisions outside OSM and CRM."""

from alembic import op

revision = "0005_lead_verification"
down_revision = "0004_website_checks"


def upgrade():
    op.execute("""
        ALTER TABLE lead_lipetsk_qualifications
            ADD COLUMN model_revision smallint NOT NULL DEFAULT 2;
        CREATE TABLE lead_lipetsk_score_history (
            business_id uuid NOT NULL,
            snapshot_at timestamptz NOT NULL,
            scoring_key text NOT NULL,
            model_revision smallint NOT NULL,
            score smallint NOT NULL CHECK (score BETWEEN 0 AND 100),
            score_breakdown jsonb,
            confidence text,
            origin text NOT NULL DEFAULT 'CALCULATION',
            calculated_at timestamptz,
            recorded_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (business_id, snapshot_at, scoring_key)
        );
        INSERT INTO lead_lipetsk_score_history
            (business_id, snapshot_at, scoring_key, model_revision, score,
             score_breakdown, confidence, calculated_at)
        SELECT business_id, snapshot_at, scoring_key, model_revision, score,
               score_breakdown, confidence, calculated_at
        FROM lead_lipetsk_qualifications;
        CREATE FUNCTION lead_lipetsk_archive_score() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP='UPDATE' THEN
                IF (NEW.snapshot_at, NEW.model_revision, NEW.score, NEW.score_breakdown, NEW.confidence)
                    IS NOT DISTINCT FROM
                   (OLD.snapshot_at, OLD.model_revision, OLD.score, OLD.score_breakdown, OLD.confidence)
                THEN RETURN NEW;
                END IF;
            END IF;
            INSERT INTO lead_lipetsk_score_history
                (business_id, snapshot_at, scoring_key, model_revision, score,
                 score_breakdown, confidence, calculated_at)
            VALUES (NEW.business_id, NEW.snapshot_at, NEW.scoring_key, NEW.model_revision,
                    NEW.score, NEW.score_breakdown, NEW.confidence, NEW.calculated_at)
            ON CONFLICT DO NOTHING;
            RETURN NEW;
        END;
        $$;
        CREATE TRIGGER lead_lipetsk_archive_score
            AFTER INSERT OR UPDATE OF scoring_key, snapshot_at ON lead_lipetsk_qualifications
            FOR EACH ROW EXECUTE FUNCTION lead_lipetsk_archive_score();
        CREATE TABLE lead_lipetsk_reviews (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            business_id uuid NOT NULL,
            kind text NOT NULL,
            decision text NOT NULL,
            reason text NOT NULL CHECK (btrim(reason) <> ''),
            source_url text,
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            CHECK (
                (kind='QUALIFICATION' AND decision IN ('COMMERCIAL','PUBLIC_INSTITUTION','UNCERTAIN'))
                OR (kind='WEBSITE' AND decision IN ('CHAIN_WEBSITE_REVIEW','UNVERIFIED','CONFIRMED','CLEARED'))
            )
        );
        CREATE INDEX lead_lipetsk_reviews_latest_idx
            ON lead_lipetsk_reviews (business_id, kind, created_at DESC, id DESC);
        CREATE TABLE lead_lipetsk_phone_audits (
            business_id uuid NOT NULL,
            snapshot_at timestamptz NOT NULL,
            has_phone_tag boolean NOT NULL,
            outcome text NOT NULL CHECK (outcome IN ('APPROVED_FIXED','MOBILE_RESTRICTED','INVALID_FORMAT','NO_TAG')),
            evidence jsonb NOT NULL,
            checked_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (business_id, snapshot_at)
        );
    """)


def downgrade():
    op.execute("""
        DROP TRIGGER lead_lipetsk_archive_score ON lead_lipetsk_qualifications;
        DROP FUNCTION lead_lipetsk_archive_score();
        ALTER TABLE lead_lipetsk_qualifications DROP COLUMN model_revision;
        DROP TABLE lead_lipetsk_phone_audits, lead_lipetsk_reviews, lead_lipetsk_score_history;
    """)
