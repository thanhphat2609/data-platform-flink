from alembic import context
from sqlalchemy import create_engine

from app.db import functions, ingestion, lake, models, operations, trials  # noqa: F401 (Alembic must know every table)

engine = create_engine(context.config.get_main_option("sqlalchemy.url") or "")
with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=models.Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
engine.dispose()
