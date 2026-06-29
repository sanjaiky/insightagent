# Database Migrations

This project uses **Alembic** for database migrations.

## Setup

Alembic is already configured and ready to use. The configuration is in:
- `alembic.ini` - Main Alembic configuration
- `alembic/env.py` - Migration environment (configured for async SQLAlchemy)
- `alembic/versions/` - Migration files directory

## Migration: Add Time Slot Fields

This migration adds support for real-time availability checking and time slot booking.

### What it does:
- Adds `start_time` and `end_time` columns to track booking time slots
- Adds `number_of_guests` column for capacity management
- Adds `status` column to track booking status (confirmed, cancelled, completed)
- Creates indexes for performance optimization
- Updates existing bookings with default values

### How to run migrations:

**Apply all pending migrations:**
```bash
alembic upgrade head
```

**Apply a specific migration:**
```bash
alembic upgrade <revision_id>
```

**Rollback to previous version:**
```bash
alembic downgrade -1
```

**Rollback to a specific revision:**
```bash
alembic downgrade <revision_id>
```

**Check current database revision:**
```bash
alembic current
```

**View migration history:**
```bash
alembic history
```

**Create a new migration (auto-generate from models):**
```bash
alembic revision --autogenerate -m "description_of_changes"
```

**Create a new empty migration:**
```bash
alembic revision -m "description_of_changes"
```

### Running the time slot fields migration:

```bash
# Apply the migration
alembic upgrade head

# Or apply the specific migration
alembic upgrade 6775b223ed10
```

### Backward Compatibility:
- Existing bookings without time slots will have `start_time` and `end_time` populated from `service_date`
- Default `number_of_guests` is set to 1
- Default `status` is set to 'confirmed'

## Legacy Migration Scripts

The old SQL and Python migration scripts are still available in this directory for reference:
- `add_time_slot_fields.sql` - SQL migration script
- `run_migration.py` - Python migration script

**Note:** These are deprecated. Use Alembic for all migrations going forward.
