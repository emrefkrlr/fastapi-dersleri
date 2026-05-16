from logging.config import fileConfig
from sqlalchemy import engine_from_config, pool
from alembic import context

# ── Ekle: Uygulama modellerini ve ayarlarını içe aktar ──
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import Base, settings
from app.models import Kategori, Islem   # Tüm modelleri import et — autogenerate için şart

# ── Alembic config nesnesi ──
config = context.config

# ── Logging ayarı ──
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# ── Autogenerate için model metadata'sı ──
target_metadata = Base.metadata

# ── DATABASE_URL'i .env'den oku ──
config.set_main_option("sqlalchemy.url", settings.database_url)


def run_migrations_offline() -> None:
    """SQL dosyasına yaz (veritabanına bağlanmadan)."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Doğrudan veritabanına uygula."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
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