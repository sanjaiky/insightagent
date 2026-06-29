"""Database initialization and schema creation."""
import asyncio
import asyncpg
from app.config import settings


async def init_database():
    """Initialize database with pgvector extension and create tables."""
    # Connect to PostgreSQL
    conn = await asyncpg.connect(
        host=settings.POSTGRES_HOST,
        port=settings.POSTGRES_PORT,
        user=settings.POSTGRES_USER,
        password=settings.POSTGRES_PASSWORD,
        database=settings.POSTGRES_DB
    )
    
    try:
        # Enable pgvector extension
        await conn.execute("CREATE EXTENSION IF NOT EXISTS vector;")
        
        # Create services table (hospitality services/amenities)
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS services (
                id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                name VARCHAR(255) NOT NULL,
                description TEXT,
                category VARCHAR(100),
                service_type VARCHAR(100),
                location VARCHAR(100),
                price DECIMAL(10, 2),
                duration_minutes INTEGER,
                capacity INTEGER,
                availability_hours VARCHAR(100),
                embedding vector(384),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        
        # Create index for vector similarity search
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS services_embedding_idx 
            ON services USING ivfflat (embedding vector_cosine_ops)
            WITH (lists = 100);
        """)
        
        # Create index on category for filtering
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS services_category_idx ON services(category);
        """)
        
        # Create bookings table (replaces orders for hospitality)
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS bookings (
                id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                booking_id VARCHAR(100) NOT NULL,
                service_id UUID NOT NULL REFERENCES services(id) ON DELETE CASCADE,
                guest_id VARCHAR(100),
                booking_date TIMESTAMP,
                service_date TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        
        # Create indexes for faster lookups
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS bookings_booking_id_idx ON bookings(booking_id);
        """)
        
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS bookings_service_id_idx ON bookings(service_id);
        """)
        
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS bookings_guest_id_idx ON bookings(guest_id);
        """)
        
        # Drop old recommendation_events table if it exists with wrong schema
        await conn.execute("""
            DROP TABLE IF EXISTS recommendation_events CASCADE;
        """)
        
        # Create recommendation_events table for A/B testing tracking
        await conn.execute("""
            CREATE TABLE recommendation_events (
                id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                service_id UUID NOT NULL REFERENCES services(id) ON DELETE CASCADE,
                method VARCHAR(50) NOT NULL,
                recommendations JSONB NOT NULL,
                response_time_ms INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        
        # Create indexes for analytics
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS recommendation_events_service_id_idx 
            ON recommendation_events(service_id);
        """)
        
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS recommendation_events_method_idx 
            ON recommendation_events(method);
        """)
        
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS recommendation_events_created_at_idx 
            ON recommendation_events(created_at);
        """)
        
        print("Database initialized successfully!")
        
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(init_database())

