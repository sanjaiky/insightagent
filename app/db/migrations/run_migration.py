"""Run database migration to add time slot fields."""
import asyncio
import asyncpg
from app.config import settings


async def run_migration():
    """Run the migration to add time slot fields to bookings table."""
    # Connect to PostgreSQL
    conn = await asyncpg.connect(
        host=settings.POSTGRES_HOST,
        port=settings.POSTGRES_PORT,
        user=settings.POSTGRES_USER,
        password=settings.POSTGRES_PASSWORD,
        database=settings.POSTGRES_DB
    )
    
    try:
        print("Starting migration: Add time slot fields to bookings table...")
        
        # Read and execute migration SQL
        migration_sql = """
        -- Add new columns to bookings table
        ALTER TABLE bookings 
        ADD COLUMN IF NOT EXISTS start_time TIMESTAMP,
        ADD COLUMN IF NOT EXISTS end_time TIMESTAMP,
        ADD COLUMN IF NOT EXISTS number_of_guests INTEGER DEFAULT 1,
        ADD COLUMN IF NOT EXISTS status VARCHAR(20) DEFAULT 'confirmed';

        -- Create index on start_time for faster availability queries
        CREATE INDEX IF NOT EXISTS bookings_start_time_idx ON bookings(start_time);

        -- Create index on end_time for faster availability queries
        CREATE INDEX IF NOT EXISTS bookings_end_time_idx ON bookings(end_time);

        -- Create composite index for availability queries
        CREATE INDEX IF NOT EXISTS bookings_service_time_idx ON bookings(service_id, start_time, end_time) 
        WHERE status != 'cancelled';

        -- Update existing bookings to have default values
        UPDATE bookings 
        SET number_of_guests = 1 
        WHERE number_of_guests IS NULL;

        UPDATE bookings 
        SET status = 'confirmed' 
        WHERE status IS NULL;

        -- For backward compatibility: populate start_time and end_time from service_date if available
        UPDATE bookings 
        SET start_time = service_date,
            end_time = service_date + INTERVAL '1 hour'
        WHERE start_time IS NULL 
          AND service_date IS NOT NULL;
        """
        
        await conn.execute(migration_sql)
        
        print("✓ Migration completed successfully!")
        print("  - Added start_time, end_time, number_of_guests, status columns")
        print("  - Created indexes for performance")
        print("  - Updated existing bookings with default values")
        
    except Exception as e:
        print(f"✗ Migration failed: {e}")
        raise
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(run_migration())
