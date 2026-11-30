from alembic import context
from app.database import connection_settings
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

engine = create_engine(
    "postgresql+psycopg://", connect_args=connection_settings(), poolclass=NullPool
)
with engine.connect() as connection:
    connection.exec_driver_sql("SELECT pg_advisory_lock(880014649)")
    connection.commit()
    context.configure(connection=connection)
    with context.begin_transaction():
        context.run_migrations()
