"""Script to run generate_bookings function to create synthetic booking data."""
import asyncio
import sys
import os
import asyncpg

# Add /app to the path so we can import from scripts and app
# In Docker, scripts are at /app/scripts and app is at /app/app
if '/app' not in sys.path:
    sys.path.insert(0, '/app')

# Import using importlib to handle the scripts module
import importlib.util
script_dir = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location(
    "generate_hospitality_data", 
    os.path.join(script_dir, "generate_hospitality_data.py")
)
generate_hospitality_data = importlib.util.module_from_spec(spec)
spec.loader.exec_module(generate_hospitality_data)
generate_bookings = generate_hospitality_data.generate_bookings

from app.config import settings


async def main():
    """Main function to run generate_bookings."""
    print("Connecting to database...")
    conn = await asyncpg.connect(
        host=settings.POSTGRES_HOST,
        port=settings.POSTGRES_PORT,
        user=settings.POSTGRES_USER,
        password=settings.POSTGRES_PASSWORD,
        database=settings.POSTGRES_DB
    )
    
    try:
        # Fetch existing service IDs from database
        print("Fetching existing service IDs from database...")
        result = await conn.fetch("SELECT id FROM services")
        service_ids = [row["id"] for row in result]
        
        if not service_ids:
            print("ERROR: No services found in database!")
            print("Please run generate_services first or use the main script to generate services.")
            return
        
        print(f"Found {len(service_ids)} services in database.")
        
        # Generate bookings
        await generate_bookings(conn, service_ids, num_bookings=10000)
        
        print("\nBooking data generation complete!")
        
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(main())
