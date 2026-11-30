from alembic import context
from app.database import connection_settings
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

engine = create_engine(
    "postgresql+psycopg://", connect_args=connection_settings(), poolclass=NullPool
)
with engine.connect() as connection:
    connection.exec_driver_sql("SELECT pg_advisory_lock(880014649)")
    schema = connection.exec_driver_sql("SELECT current_schema()").scalar_one()
    connection.commit()
    context.configure(connection=connection, version_table_schema=schema)
    with context.begin_transaction():
        context.run_migrations()
