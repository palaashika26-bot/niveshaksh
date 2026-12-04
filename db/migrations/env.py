from alembic import context

from app.config import Settings
from app.database import create_database_engine


if context.is_offline_mode():
    context.configure(dialect_name="postgresql", transactional_ddl=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = create_database_engine(Settings())
    try:
        with engine.connect() as connection:
            context.configure(connection=connection, transactional_ddl=True)
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()
