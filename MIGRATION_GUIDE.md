# Database Migration Guide

This project uses **Alembic** for database migrations. Alembic is the standard migration tool for SQLAlchemy.

## Setup

Alembic is already configured and ready to use. The setup includes:

- ✅ Alembic added to `requirements.txt`
- ✅ `alembic.ini` configured
- ✅ `alembic/env.py` configured for async SQLAlchemy
- ✅ Models imported for autogenerate support

### Important: Use Virtual Environment

**You must use a virtual environment** with the correct dependencies. The system SQLAlchemy may be outdated.

```bash
# Create virtual environment
python3 -m venv venv

# Activate it
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install --upgrade pip
pip install -r requirements.txt

# Now you can use Alembic
alembic upgrade head
```

## Running Migrations

You have **two options** for running Alembic migrations:

### Option 1: Run Locally (Recommended for Development)

If you have PostgreSQL accessible from your host machine (port 5432 is exposed):

```bash
# Make sure virtual environment is activated
source venv/bin/activate

# Set environment variables (or use .env file)
export POSTGRES_HOST=localhost
export POSTGRES_PORT=5432
export POSTGRES_USER=postgres
export POSTGRES_PASSWORD=postgres
export POSTGRES_DB=recommendation_db

# Run migrations
alembic upgrade head
```

### Option 2: Run in Docker Container

If you prefer to run migrations inside the Docker container:

```bash
# Make sure services are running
docker-compose up -d postgres redis

# Run Alembic inside the API container
docker-compose exec api alembic upgrade head

# Or check current version
docker-compose exec api alembic current

# Or view history
docker-compose exec api alembic history
```

**Note:** The `alembic` directory and `alembic.ini` are mounted as volumes in the API container, so migrations are accessible.

## Quick Reference

### Apply Migrations

```bash
# Locally
alembic upgrade head

# In Docker
docker-compose exec api alembic upgrade head
```

### Rollback Migrations

```bash
# Locally
alembic downgrade -1

# In Docker
docker-compose exec api alembic downgrade -1
```

### Check Status

```bash
# Locally
alembic current

# In Docker
docker-compose exec api alembic current
```

### Create New Migrations

```bash
# Locally
alembic revision --autogenerate -m "description_of_changes"

# In Docker
docker-compose exec api alembic revision --autogenerate -m "description_of_changes"
```

## Current Migration

### Add Time Slot Fields (`6775b223ed10`)

This migration adds real-time availability support:

**Added columns:**
- `bookings.start_time` - Start time of booking slot
- `bookings.end_time` - End time of booking slot
- `bookings.number_of_guests` - Number of guests (capacity management)
- `bookings.status` - Booking status (confirmed, cancelled, completed)

**Added indexes:**
- `bookings_start_time_idx` - Index on start_time
- `bookings_end_time_idx` - Index on end_time
- `bookings_service_time_idx` - Composite index for availability queries

**To apply:**
```bash
# Locally
alembic upgrade head

# Or in Docker
docker-compose exec api alembic upgrade head
```

## Workflow

### 1. Make Model Changes

Edit your SQLAlchemy models in `app/db/models.py`:

```python
class Booking(Base):
    # ... existing fields ...
    new_field = Column(String(100), nullable=True)  # Add new field
```

### 2. Generate Migration

```bash
# Locally
alembic revision --autogenerate -m "add_new_field_to_booking"

# Or in Docker
docker-compose exec api alembic revision --autogenerate -m "add_new_field_to_booking"
```

### 3. Review Migration

Always review the generated migration file in `alembic/versions/` before applying:

```python
def upgrade() -> None:
    op.add_column('bookings', sa.Column('new_field', sa.String(length=100), nullable=True))

def downgrade() -> None:
    op.drop_column('bookings', 'new_field')
```

### 4. Apply Migration

```bash
# Locally
alembic upgrade head

# Or in Docker
docker-compose exec api alembic upgrade head
```

### 5. Test

Verify the migration worked correctly and test your application.

## Configuration Details

### Database Connection

The migration environment automatically uses settings from `app.config.settings`:

- `POSTGRES_HOST`
- `POSTGRES_PORT`
- `POSTGRES_USER`
- `POSTGRES_PASSWORD`
- `POSTGRES_DB`

You can override the connection string in `alembic.ini` if needed.

### Async Support

The `alembic/env.py` is configured to work with async SQLAlchemy. Migrations run in async mode automatically.

### Model Import

All models are imported in `alembic/env.py` for autogenerate support:
- `Service`
- `Booking`
- `RecommendationEvent`

## Best Practices

1. **Always review auto-generated migrations** - Alembic can't detect all changes
2. **Test migrations on development first** - Never run untested migrations in production
3. **Backup before migrating** - Always backup production databases
4. **Use descriptive migration messages** - Make it clear what each migration does
5. **Never edit applied migrations** - Create a new migration to fix issues
6. **Keep migrations small** - One logical change per migration
7. **Test rollback** - Ensure downgrade functions work correctly

## Troubleshooting

### Migration conflicts

If you have migration conflicts:
```bash
# Check current state
alembic current

# View history
alembic history

# Resolve conflicts manually if needed
```

### Connection issues

If migrations fail to connect:
1. Check database settings in `.env` or `app/config.py`
2. Verify database is running: `docker-compose ps postgres`
3. Check network connectivity
4. For Docker: Ensure you're using `POSTGRES_HOST=postgres` (service name)

### Autogenerate not detecting changes

If autogenerate misses changes:
1. Ensure models are imported in `alembic/env.py`
2. Check that `target_metadata` is set correctly
3. Create manual migration if needed

## Additional Resources

- [Alembic Documentation](https://alembic.sqlalchemy.org/)
- [SQLAlchemy Migrations Guide](https://docs.sqlalchemy.org/en/20/core/metadata.html)
- Project migration files: `alembic/versions/`
- Configuration: `alembic.ini` and `alembic/env.py`
