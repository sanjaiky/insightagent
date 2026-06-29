-- Initialize pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;

-- Create services table (hospitality services/amenities)
CREATE TABLE IF NOT EXISTS services (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    description TEXT,
    category VARCHAR(100),  -- e.g., "Spa & Wellness", "Dining", "Recreation", "Transportation"
    service_type VARCHAR(100),  -- e.g., "Amenity", "Experience", "Add-on", "Package"
    location VARCHAR(100),  -- e.g., "On-site", "Pool Area", "Spa Wing", "Off-site"
    price DECIMAL(10, 2),
    duration_minutes INTEGER,  -- Duration in minutes (NULL for ongoing services)
    capacity INTEGER,  -- Max capacity (NULL for unlimited)
    availability_hours VARCHAR(100),  -- e.g., "9:00-21:00", "24/7"
    embedding vector(384),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create index for vector similarity search
CREATE INDEX IF NOT EXISTS services_embedding_idx 
ON services USING ivfflat (embedding vector_cosine_ops)
WITH (lists = 100);

-- Create index on category for filtering
CREATE INDEX IF NOT EXISTS services_category_idx ON services(category);

-- Create bookings table (replaces orders for hospitality)
CREATE TABLE IF NOT EXISTS bookings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    booking_id VARCHAR(100) NOT NULL,  -- Guest booking/reservation ID
    service_id UUID NOT NULL REFERENCES services(id) ON DELETE CASCADE,
    guest_id VARCHAR(100),  -- Optional: track guest for personalization
    booking_date TIMESTAMP,  -- When the service was booked
    service_date TIMESTAMP,  -- When the service was used
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create indexes for faster lookups
CREATE INDEX IF NOT EXISTS bookings_booking_id_idx ON bookings(booking_id);
CREATE INDEX IF NOT EXISTS bookings_service_id_idx ON bookings(service_id);
CREATE INDEX IF NOT EXISTS bookings_guest_id_idx ON bookings(guest_id);

-- Create recommendation_events table for A/B testing tracking
CREATE TABLE IF NOT EXISTS recommendation_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    service_id UUID NOT NULL REFERENCES services(id) ON DELETE CASCADE,
    method VARCHAR(50) NOT NULL,
    recommendations JSONB NOT NULL,
    response_time_ms INTEGER NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create indexes for analytics
CREATE INDEX IF NOT EXISTS recommendation_events_service_id_idx 
ON recommendation_events(service_id);

CREATE INDEX IF NOT EXISTS recommendation_events_method_idx 
ON recommendation_events(method);

CREATE INDEX IF NOT EXISTS recommendation_events_created_at_idx 
ON recommendation_events(created_at);

