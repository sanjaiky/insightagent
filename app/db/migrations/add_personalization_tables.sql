-- Migration: Add guest personalization tables
-- This migration adds tables for guest preferences, activity tracking, and recommendation conversion tracking

-- Create guest_preferences table
CREATE TABLE IF NOT EXISTS guest_preferences (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    guest_id VARCHAR(100) NOT NULL,
    preferences JSONB NOT NULL DEFAULT '{}',
    dietary_restrictions JSONB,
    preferred_categories JSONB,
    preferred_price_range VARCHAR(20),
    preferred_times JSONB,
    special_occasions JSONB,
    allergies JSONB,
    room_preferences JSONB,
    loyalty_tier VARCHAR(50) DEFAULT 'regular',
    lifetime_value DECIMAL(10, 2) DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL
);

-- Create index on guest_id for fast lookups
CREATE INDEX IF NOT EXISTS guest_preferences_guest_id_idx ON guest_preferences(guest_id);

-- Create guest_activities table for behavioral tracking
CREATE TABLE IF NOT EXISTS guest_activities (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    guest_id VARCHAR(100) NOT NULL,
    activity_type VARCHAR(50) NOT NULL,
    service_id UUID REFERENCES services(id) ON DELETE SET NULL,
    activity_metadata JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL
);

-- Create indexes for guest_activities
CREATE INDEX IF NOT EXISTS guest_activities_guest_id_idx ON guest_activities(guest_id);
CREATE INDEX IF NOT EXISTS guest_activities_created_at_idx ON guest_activities(created_at);
CREATE INDEX IF NOT EXISTS guest_activities_service_id_idx ON guest_activities(service_id);
CREATE INDEX IF NOT EXISTS guest_activities_activity_type_idx ON guest_activities(activity_type);

-- Create recommendation_conversions table for tracking conversion rates
CREATE TABLE IF NOT EXISTS recommendation_conversions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    guest_id VARCHAR(100) NOT NULL,
    recommended_service_id UUID NOT NULL REFERENCES services(id) ON DELETE CASCADE,
    source_service_id UUID REFERENCES services(id) ON DELETE SET NULL,
    recommendation_method VARCHAR(50) NOT NULL,
    shown_at TIMESTAMP NOT NULL,
    booked_at TIMESTAMP,
    booking_id VARCHAR(100),
    conversion_time_hours DECIMAL(6, 2),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL
);

-- Create indexes for recommendation_conversions
CREATE INDEX IF NOT EXISTS recommendation_conversions_guest_id_idx ON recommendation_conversions(guest_id);
CREATE INDEX IF NOT EXISTS recommendation_conversions_shown_at_idx ON recommendation_conversions(shown_at);
CREATE INDEX IF NOT EXISTS recommendation_conversions_booked_at_idx ON recommendation_conversions(booked_at);
CREATE INDEX IF NOT EXISTS recommendation_conversions_recommended_service_id_idx ON recommendation_conversions(recommended_service_id);
CREATE INDEX IF NOT EXISTS recommendation_conversions_source_service_id_idx ON recommendation_conversions(source_service_id);

-- Add comment for documentation
COMMENT ON TABLE guest_preferences IS 'Stores explicit guest preferences for personalization';
COMMENT ON TABLE guest_activities IS 'Tracks guest interactions and behavior for behavioral analytics';
COMMENT ON TABLE recommendation_conversions IS 'Tracks which recommendations lead to bookings for optimization';
