from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from daemon.qpp_daemon.db.models import Base
from daemon.qpp_daemon.config import load_config

# this is the Alembic Config object
config = context.config

# Interpret the config file for Python logging.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Add your model's MetaData object here
# for 'autogenerate' support
target_metadata = Base.metadata

# Load config for potential database URL override
cfg = load_config()
db_url = f"sqlite:///{cfg.daemon.host}/not_used_for_sqlite"
# Actually we use file-based SQLite; let's derive from default storage
from pathlib import Path
storage_db = Path.home() / ".qwen-pp" / "db" / "qpp.db"
db_url = f"sqlite:///{storage_db}"

def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url") or db_url
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        {"sqlalchemy.url": db_url},
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
