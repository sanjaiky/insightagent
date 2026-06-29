# Quick Fix: Run Database Migration

The error you're seeing is because the database schema hasn't been updated with the new time slot fields. You need to run the Alembic migration.

## Run Migration in Docker

Since you're running the API in Docker, run the migration inside the container:

```bash
docker-compose exec api alembic upgrade head
```

This will:
- Add `start_time`, `end_time`, `number_of_guests`, and `status` columns to the `bookings` table
- Create indexes for performance
- Set default values for existing bookings

## Verify Migration

After running the migration, verify it worked:

```bash
docker-compose exec api alembic current
```

You should see: `6775b223ed10 (head)`

## Alternative: Run Locally

If you have a virtual environment set up locally and PostgreSQL is accessible:

```bash
source venv/bin/activate
alembic upgrade head
```

## After Migration

Once the migration is complete, the API should work correctly. The error will be resolved because the database will have all the required columns.
