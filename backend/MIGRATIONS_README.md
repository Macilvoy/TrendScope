# Alembic setup

This adds Alembic for the existing TrendScope SQLAlchemy metadata.

## Safety behavior

- Alembic uses `app.config.settings.database_url` and the same
  `create_database_engine()` URL resolution / SQLite pragmas as the app.
- The first revision creates only `observations` and `collection_outcomes`.
- If either table already exists (for example, created by the application's
  `Base.metadata.create_all()` startup path), the migration verifies its
  required columns and adds any missing observation indexes. It does not
  recreate or clear existing tables.
- The initial downgrade is deliberately a no-op. The tables may predate
  Alembic, so automatically dropping them could destroy stored history.

## Before first migration

1. Stop the TrendScope backend so no writes are happening.
2. Back up the configured SQLite database. For the default path, from the
   project root:

   ```powershell
   Copy-Item .\data\database\trendscope.db .\data\database\trendscope.db.pre-alembic.bak
   ```

   If SQLite WAL mode is active, stop the backend first and ensure the `-wal`
   and `-shm` files are checkpointed/closed before copying. Prefer SQLite's
   `.backup` command if the database is actively in use.
3. From `backend`, with the project virtual environment:

   ```powershell
   ..\.venv\Scripts\python.exe -m alembic -c alembic.ini upgrade head
   ```

4. Verify:

   ```powershell
   ..\.venv\Scripts\python.exe -m alembic -c alembic.ini current
   ```

   Expected revision: `20261128_01`.

For a fresh database, the same `upgrade head` command creates the two tables.
For an existing database where the tables were already created by SQLAlchemy,
the migration validates them and records the Alembic revision without
recreating them.

Do not run `alembic revision --autogenerate` as part of this initial setup.
