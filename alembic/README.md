# Alembic Migrations

This directory contains Alembic database migration scripts.

## Prerequisites

**⚠️ Important:** You must use a virtual environment with the correct dependencies installed.

```bash
# Create and activate virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install --upgrade pip
pip install -r requirements.txt
```

Without a virtual environment, you may encounter import errors due to outdated system packages.

## Quick Start

### Apply all pending migrations:
```bash
alembic upgrade head
```

### Rollback last migration:
```bash
alembic downgrade -1
```

### Check current database version:
```bash
alembic current
```

### View migration history:
```bash
alembic history
```

## Creating New Migrations

### Auto-generate from models (recommended):
```bash
alembic revision --autogenerate -m "description_of_changes"
```

This will automatically detect changes in your SQLAlchemy models and generate the migration.

### Create empty migration:
```bash
alembic revision -m "description_of_changes"
```

Then manually write the `upgrade()` and `downgrade()` functions.

## Configuration

- **alembic.ini** - Main configuration file
- **env.py** - Migration environment (configured for async SQLAlchemy)
- **versions/** - Migration files directory

The configuration automatically uses database settings from `app.config.settings`.

## Important Notes

1. **Always review auto-generated migrations** before applying them
2. **Test migrations** on a development database first
3. **Backup your database** before running migrations in production
4. **Never edit existing migration files** that have been applied to production

## Migration Files

Migration files are stored in `alembic/versions/` and follow the naming pattern:
`<revision_id>_<description>.py`

Each migration file contains:
- `revision` - Unique identifier for this migration
- `down_revision` - Previous migration (forms a chain)
- `upgrade()` - Function to apply the migration
- `downgrade()` - Function to rollback the migration
