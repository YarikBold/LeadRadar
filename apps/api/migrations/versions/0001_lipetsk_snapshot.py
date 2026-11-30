"""Persistent OSM snapshot and refresh state for Lipetsk."""

from alembic import op

revision = "0001_lipetsk_snapshot"
down_revision = None


def upgrade():
    op.execute("""
        CREATE TABLE osm_lipetsk_snapshot (
            relation_id bigint PRIMARY KEY,
            refreshed_at timestamptz,
            osm_timestamp timestamptz,
            provider text,
            fetched integer,
            next_attempt_at timestamptz NOT NULL DEFAULT 'epoch',
            last_error text
        )
    """)
    op.execute("""
        CREATE TABLE osm_lipetsk_objects (
            id uuid PRIMARY KEY,
            osm_type text NOT NULL CHECK (osm_type IN ('node', 'way', 'relation')),
            osm_id bigint NOT NULL CHECK (osm_id > 0),
            canonical_id uuid NOT NULL REFERENCES osm_lipetsk_objects(id)
                DEFERRABLE INITIALLY DEFERRED,
            name text NOT NULL,
            category text NOT NULL,
            categories text[] NOT NULL,
            district text,
            location geometry(Point, 4326) NOT NULL,
            tags jsonb NOT NULL,
            website_status text NOT NULL CHECK (
                website_status IN ('NOT_TAGGED_IN_OSM', 'TAGGED_IN_OSM')
            ),
            has_phone boolean NOT NULL,
            address text,
            rating numeric CHECK (rating BETWEEN 0 AND 5),
            fetched_at timestamptz NOT NULL,
            UNIQUE (osm_type, osm_id)
        )
    """)
    op.execute(
        "CREATE INDEX osm_lipetsk_location_idx ON osm_lipetsk_objects USING GiST (location)"
    )
    op.execute("""
        CREATE INDEX osm_lipetsk_category_idx ON osm_lipetsk_objects (category, osm_type, osm_id)
        WHERE id = canonical_id
    """)
    op.execute("""
        CREATE INDEX osm_lipetsk_categories_idx ON osm_lipetsk_objects USING GIN (categories)
        WHERE id = canonical_id
    """)


def downgrade():
    op.execute("DROP TABLE osm_lipetsk_objects")
    op.execute("DROP TABLE osm_lipetsk_snapshot")
