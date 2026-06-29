"""SQLAlchemy ORM models for the database."""
from datetime import datetime
from uuid import UUID, uuid4
from sqlalchemy import Column, String, Text, Integer, Numeric, DateTime, ForeignKey, JSON
from sqlalchemy.dialects.postgresql import UUID as PGUUID, JSONB
from sqlalchemy.orm import relationship
from pgvector.sqlalchemy import Vector
from app.database import Base


class Service(Base):
    """Service model for hospitality services/amenities."""
    __tablename__ = "services"
    
    id = Column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    category = Column(String(100), nullable=True)
    service_type = Column(String(100), nullable=True)
    location = Column(String(100), nullable=True)
    price = Column(Numeric(10, 2), nullable=True)
    duration_minutes = Column(Integer, nullable=True)
    capacity = Column(Integer, nullable=True)
    availability_hours = Column(String(100), nullable=True)
    embedding = Column(Vector(384), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Relationships
    bookings = relationship("Booking", back_populates="service", cascade="all, delete-orphan")
    recommendation_events = relationship("RecommendationEvent", back_populates="service", cascade="all, delete-orphan")
    guest_activities = relationship("GuestActivity", back_populates="service")
    
    def __repr__(self):
        return f"<Service(id={self.id}, name={self.name})>"


class Booking(Base):
    """Booking model for service bookings/reservations."""
    __tablename__ = "bookings"
    
    id = Column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    booking_id = Column(String(100), nullable=False)
    service_id = Column(PGUUID(as_uuid=True), ForeignKey("services.id", ondelete="CASCADE"), nullable=False)
    guest_id = Column(String(100), nullable=True)
    booking_date = Column(DateTime, nullable=True)
    service_date = Column(DateTime, nullable=True)
    # Time slot fields for real-time availability
    start_time = Column(DateTime, nullable=True)  # Start time of the booking slot
    end_time = Column(DateTime, nullable=True)  # End time of the booking slot
    number_of_guests = Column(Integer, nullable=True, default=1)  # Number of guests for capacity management
    status = Column(String(20), nullable=True, default="confirmed")  # confirmed, cancelled, completed
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Relationships
    service = relationship("Service", back_populates="bookings")
    
    def __repr__(self):
        return f"<Booking(id={self.id}, booking_id={self.booking_id}, service_id={self.service_id})>"


class RecommendationEvent(Base):
    """Recommendation event model for A/B testing tracking."""
    __tablename__ = "recommendation_events"
    
    id = Column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    service_id = Column(PGUUID(as_uuid=True), ForeignKey("services.id", ondelete="CASCADE"), nullable=False)
    method = Column(String(50), nullable=False)
    recommendations = Column(JSONB, nullable=False)
    response_time_ms = Column(Integer, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Relationships
    service = relationship("Service", back_populates="recommendation_events")
    
    def __repr__(self):
        return f"<RecommendationEvent(id={self.id}, service_id={self.service_id}, method={self.method})>"


class GuestPreference(Base):
    """Guest preferences and explicit profile data."""
    __tablename__ = "guest_preferences"
    
    id = Column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    guest_id = Column(String(100), nullable=False, index=True)
    preferences = Column(JSONB, nullable=False, default={})  # Flexible preferences JSON
    dietary_restrictions = Column(JSONB, nullable=True)  # e.g., ["vegetarian", "gluten-free"]
    preferred_categories = Column(JSONB, nullable=True)  # ["Spa & Wellness", "Dining"]
    preferred_price_range = Column(String(20), nullable=True)  # "budget", "mid-range", "premium"
    preferred_times = Column(JSONB, nullable=True)  # ["morning", "evening"] or specific hours
    special_occasions = Column(JSONB, nullable=True)  # ["anniversary", "birthday"]
    allergies = Column(JSONB, nullable=True)
    room_preferences = Column(JSONB, nullable=True)  # ["ocean_view", "quiet_floor"]
    loyalty_tier = Column(String(50), nullable=True, default="regular")  # "new", "regular", "vip", "platinum"
    lifetime_value = Column(Numeric(10, 2), nullable=True, default=0)  # Total revenue from guest
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    def __repr__(self):
        return f"<GuestPreference(guest_id={self.guest_id}, loyalty_tier={self.loyalty_tier})>"


class GuestActivity(Base):
    """Track guest interactions and behavior for personalization."""
    __tablename__ = "guest_activities"
    
    id = Column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    guest_id = Column(String(100), nullable=False, index=True)
    activity_type = Column(String(50), nullable=False)  # "view", "search", "recommendation_shown", "cart_add", "booking"
    service_id = Column(PGUUID(as_uuid=True), ForeignKey("services.id", ondelete="SET NULL"), nullable=True)
    activity_metadata = Column(JSONB, nullable=True)  # Additional context (search_query, recommendation_method, etc.)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    
    # Relationships
    service = relationship("Service")
    
    def __repr__(self):
        return f"<GuestActivity(guest_id={self.guest_id}, activity_type={self.activity_type})>"


class RecommendationConversion(Base):
    """Track which recommendations lead to bookings for optimization."""
    __tablename__ = "recommendation_conversions"
    
    id = Column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    guest_id = Column(String(100), nullable=False, index=True)
    recommended_service_id = Column(PGUUID(as_uuid=True), ForeignKey("services.id", ondelete="CASCADE"), nullable=False)
    source_service_id = Column(PGUUID(as_uuid=True), ForeignKey("services.id", ondelete="SET NULL"), nullable=True)
    recommendation_method = Column(String(50), nullable=False)  # "content_based", "cooccurrence", "personalized", "bundle"
    shown_at = Column(DateTime, nullable=False, index=True)
    booked_at = Column(DateTime, nullable=True, index=True)
    booking_id = Column(String(100), nullable=True)
    conversion_time_hours = Column(Numeric(6, 2), nullable=True)  # Time from show to booking
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Relationships
    recommended_service = relationship("Service", foreign_keys=[recommended_service_id])
    source_service = relationship("Service", foreign_keys=[source_service_id])
    
    def __repr__(self):
        return f"<RecommendationConversion(guest_id={self.guest_id}, recommended_service_id={self.recommended_service_id}, booked={self.booked_at is not None})>"
