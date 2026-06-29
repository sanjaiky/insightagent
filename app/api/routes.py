"""API routes for the recommendation engine."""
import time
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_, delete, func, distinct, and_, Integer, cast
from typing import Optional, Literal, List
from uuid import UUID

from app.api.dependencies import get_db
from app.services.stream_service import stream_service
from app.services.content_recommender import content_recommender
from app.services.cooccurrence_recommender import cooccurrence_recommender
from app.models.recommendation import RecommendationResponse
from app.models.service import Service as ServicePydantic, ServiceCreate
from app.models.guest import (
    GuestProfile, GuestSummary, BookingDetail, 
    GuestPersona, UpsellOpportunity,
    GuestPreferenceCreate, GuestPreferenceResponse,
    PersonalizedRecommendationRequest, PersonalizedRecommendationResponse,
    BundleRecommendation
)
from app.models.availability import (
    AvailabilityCheckRequest, AvailabilityCheckResponse,
    TimeSlotRequest, TimeSlotResponse,
    BookingCreate as AvailabilityBookingCreate, BookingResponse as AvailabilityBookingResponse,
    BookingUpdate as AvailabilityBookingUpdate
)
from app.db.models import (
    Service, RecommendationEvent, Booking,
    GuestPreference, GuestActivity, RecommendationConversion
)
from app.services.availability_service import availability_service
from app.services.embedding_service import embedding_service
from app.services.personalized_recommender import personalized_recommender
from sqlalchemy import func, distinct


router = APIRouter()


async def _generate_recommendations(
    *,
    db: AsyncSession,
    service_id: UUID,
    method: Literal["content_based", "cooccurrence"],
    limit: int,
) -> RecommendationResponse:
    """
    Common helper to fetch recommendations using a specific method
    and perform logging/metrics.
    """
    start_time = time.time()
    
    try:
        if method == "content_based":
            recommendations = await content_recommender.get_recommendations(
                db=db,
                service_id=service_id,
                limit=limit,
            )
        else:
            recommendations = await cooccurrence_recommender.get_recommendations(
                db=db,
                service_id=service_id,
                limit=limit,
            )
        
        response = RecommendationResponse(
            service_id=service_id,
            recommendations=recommendations,
            method_used=method,
            total_recommendations=len(recommendations),
        )
        
        # Calculate response time
        response_time_ms = int((time.time() - start_time) * 1000)
        
        # Log to Redis Stream (async, don't wait)
        recommendations_data = [
            {
                "id": str(rec.id),
                "name": rec.name,
                "score": rec.score
            }
            for rec in response.recommendations
        ]
        
        await stream_service.log_recommendation_event(
            service_id=service_id,
            method=response.method_used,
            recommendations=recommendations_data,
            response_time_ms=response_time_ms
        )
        
        # Also log to PostgreSQL for analytics
        await log_recommendation_to_db(
            db=db,
            service_id=service_id,
            method=response.method_used,
            recommendations=[str(rec.id) for rec in response.recommendations],
            response_time_ms=response_time_ms
        )
        
        return response
        
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@router.get("/recommendations/{service_id}", response_model=RecommendationResponse)
async def get_recommendations(
    service_id: UUID,
    method: Optional[Literal["content_based", "cooccurrence"]] = Query(
        None,
        description=(
            "Recommendation method. If omitted, defaults to 'content_based'. "
            "For explicit methods, prefer the dedicated endpoints."
        ),
    ),
    limit: int = Query(5, ge=1, le=20, description="Maximum number of recommendations"),
    db: AsyncSession = Depends(get_db),
):
    """
    Get hospitality service recommendations.
    
    This endpoint no longer uses A/B testing. If no method is specified,
    it defaults to the content-based recommender. For explicit control,
    use the method-specific endpoints.
    """
    selected_method: Literal["content_based", "cooccurrence"] = (
        method if method is not None else "content_based"
    )
    return await _generate_recommendations(
        db=db,
        service_id=service_id,
        method=selected_method,
        limit=limit,
    )


@router.get(
    "/recommendations/content-based/{service_id}",
    response_model=RecommendationResponse,
)
async def get_content_based_recommendations(
    service_id: UUID,
    limit: int = Query(5, ge=1, le=20, description="Maximum number of recommendations"),
    db: AsyncSession = Depends(get_db),
):
    """
    Get recommendations using the content-based (pgvector) method.
    """
    return await _generate_recommendations(
        db=db,
        service_id=service_id,
        method="content_based",
        limit=limit,
    )


@router.get(
    "/recommendations/cooccurrence/{service_id}",
    response_model=RecommendationResponse,
)
async def get_cooccurrence_recommendations(
    service_id: UUID,
    limit: int = Query(5, ge=1, le=20, description="Maximum number of recommendations"),
    db: AsyncSession = Depends(get_db),
):
    """
    Get recommendations using the co-occurrence method.
    """
    return await _generate_recommendations(
        db=db,
        service_id=service_id,
        method="cooccurrence",
        limit=limit,
    )


async def log_recommendation_to_db(
    db: AsyncSession,
    service_id: UUID,
    method: str,
    recommendations: list[str],
    response_time_ms: int
):
    """Log recommendation event to PostgreSQL."""
    import json
    event = RecommendationEvent(
        service_id=service_id,
        method=method,
        recommendations=recommendations,
        response_time_ms=response_time_ms
    )
    db.add(event)
    await db.commit()


@router.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "recommendation-engine"}


@router.get("/services", response_model=List[ServicePydantic])
async def list_services(
    category: Optional[str] = Query(None, description="Filter by category"),
    service_type: Optional[str] = Query(None, description="Filter by service type"),
    limit: int = Query(100, ge=1, le=500),
    db: AsyncSession = Depends(get_db)
):
    """List all services with optional filtering."""
    query = select(Service)
    
    if category:
        query = query.where(Service.category == category)
    if service_type:
        query = query.where(Service.service_type == service_type)
    
    query = query.limit(limit)
    result = await db.execute(query)
    services = result.scalars().all()
    
    return [
        ServicePydantic(
            id=s.id,
            name=s.name,
            description=s.description,
            category=s.category,
            service_type=s.service_type,
            location=s.location,
            price=float(s.price) if s.price else None,
            duration_minutes=s.duration_minutes,
            capacity=s.capacity,
            availability_hours=s.availability_hours,
            created_at=s.created_at
        )
        for s in services
    ]


@router.get("/services/search", response_model=List[ServicePydantic])
async def search_services(
    q: str = Query(..., description="Search query"),
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db)
):
    """Search services by name or description."""
    query = select(Service).where(
        or_(
            Service.name.ilike(f"%{q}%"),
            Service.description.ilike(f"%{q}%")
        )
    ).limit(limit)
    
    result = await db.execute(query)
    services = result.scalars().all()
    
    return [
        ServicePydantic(
            id=s.id,
            name=s.name,
            description=s.description,
            category=s.category,
            service_type=s.service_type,
            location=s.location,
            price=float(s.price) if s.price else None,
            duration_minutes=s.duration_minutes,
            capacity=s.capacity,
            availability_hours=s.availability_hours,
            created_at=s.created_at
        )
        for s in services
    ]


@router.get("/services/{service_id}", response_model=ServicePydantic)
async def get_service(
    service_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    """Get a single hospitality service by ID."""
    result = await db.execute(select(Service).where(Service.id == service_id))
    service = result.scalar_one_or_none()
    
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")
    
    return ServicePydantic(
        id=service.id,
        name=service.name,
        description=service.description,
        category=service.category,
        service_type=service.service_type,
        location=service.location,
        price=float(service.price) if service.price else None,
        duration_minutes=service.duration_minutes,
        capacity=service.capacity,
        availability_hours=service.availability_hours,
        created_at=service.created_at
    )


@router.post("/services", response_model=ServicePydantic, status_code=201)
async def create_service(
    service_data: ServiceCreate,
    db: AsyncSession = Depends(get_db)
):
    """Create a new hospitality service."""
    # Create the service in the database
    new_service = Service(
        name=service_data.name,
        description=service_data.description,
        category=service_data.category,
        service_type=service_data.service_type,
        location=service_data.location,
        price=service_data.price,
        duration_minutes=service_data.duration_minutes,
        capacity=service_data.capacity,
        availability_hours=service_data.availability_hours,
    )
    
    db.add(new_service)
    await db.flush()  # Flush to get the ID
    
    # Generate embedding for the new service
    embedding = embedding_service.generate_service_embedding(
        name=new_service.name,
        description=new_service.description,
        category=new_service.category,
        service_type=new_service.service_type,
        location=new_service.location,
        price=float(new_service.price) if new_service.price else None,
        duration_minutes=new_service.duration_minutes,
        availability_hours=new_service.availability_hours
    )
    new_service.embedding = embedding
    
    await db.commit()
    await db.refresh(new_service)
    
    return ServicePydantic(
        id=new_service.id,
        name=new_service.name,
        description=new_service.description,
        category=new_service.category,
        service_type=new_service.service_type,
        location=new_service.location,
        price=float(new_service.price) if new_service.price else None,
        duration_minutes=new_service.duration_minutes,
        capacity=new_service.capacity,
        availability_hours=new_service.availability_hours,
        created_at=new_service.created_at
    )


@router.put("/services/{service_id}", response_model=ServicePydantic)
async def update_service(
    service_id: UUID,
    service_data: ServiceCreate,
    db: AsyncSession = Depends(get_db)
):
    """Update an existing hospitality service."""
    result = await db.execute(select(Service).where(Service.id == service_id))
    service = result.scalar_one_or_none()
    
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")
    
    # Update service fields
    service.name = service_data.name
    service.description = service_data.description
    service.category = service_data.category
    service.service_type = service_data.service_type
    service.location = service_data.location
    service.price = service_data.price
    service.duration_minutes = service_data.duration_minutes
    service.capacity = service_data.capacity
    service.availability_hours = service_data.availability_hours
    
    # Regenerate embedding with updated data
    embedding = embedding_service.generate_service_embedding(
        name=service.name,
        description=service.description,
        category=service.category,
        service_type=service.service_type,
        location=service.location,
        price=float(service.price) if service.price else None,
        duration_minutes=service.duration_minutes,
        availability_hours=service.availability_hours
    )
    service.embedding = embedding
    
    await db.commit()
    await db.refresh(service)
    
    return ServicePydantic(
        id=service.id,
        name=service.name,
        description=service.description,
        category=service.category,
        service_type=service.service_type,
        location=service.location,
        price=float(service.price) if service.price else None,
        duration_minutes=service.duration_minutes,
        capacity=service.capacity,
        availability_hours=service.availability_hours,
        created_at=service.created_at
    )


@router.delete("/services/{service_id}", status_code=204)
async def delete_service(
    service_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    """Delete a hospitality service."""
    # Check if service exists
    result = await db.execute(select(Service).where(Service.id == service_id))
    service = result.scalar_one_or_none()
    
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")
    
    # Delete the service
    await db.execute(delete(Service).where(Service.id == service_id))
    await db.commit()
    
    return


# ==================== Guest Profile Endpoints ====================

@router.get("/guests/search", response_model=List[GuestSummary])
async def search_guests(
    q: Optional[str] = Query(None, description="Search by guest_id"),
    limit: int = Query(50, ge=1, le=200, description="Maximum number of results"),
    db: AsyncSession = Depends(get_db)
):
    """Search for guests by guest_id."""
    query = select(
        Booking.guest_id,
        func.count(Booking.id).label('total_bookings'),
        func.sum(Service.price).label('total_spent'),
        func.max(Booking.booking_date).label('last_booking_date')
    ).join(Service, Booking.service_id == Service.id)
    
    if q:
        query = query.where(Booking.guest_id.ilike(f"%{q}%"))
    
    query = query.group_by(Booking.guest_id).order_by(
        func.max(Booking.booking_date).desc()
    ).limit(limit)
    
    result = await db.execute(query)
    rows = result.all()
    
    guests = []
    for row in rows:
        # Get favorite category for this guest
        category_query = select(
            Service.category,
            func.count(Booking.id).label('count')
        ).join(Booking, Service.id == Booking.service_id).where(
            Booking.guest_id == row.guest_id
        ).group_by(Service.category).order_by(func.count(Booking.id).desc()).limit(1)
        
        category_result = await db.execute(category_query)
        favorite_category_row = category_result.first()
        favorite_category = favorite_category_row[0] if favorite_category_row else None
        
        # Determine persona type based on bookings (simplified for search)
        if favorite_category:
            if favorite_category == "Spa & Wellness":
                persona_type = "Wellness Enthusiast"
            elif favorite_category == "Dining":
                persona_type = "Food Connoisseur"
            elif favorite_category == "Recreation":
                persona_type = "Adventure Seeker"
            else:
                persona_type = "Valued Guest"
        else:
            persona_type = None
        
        guests.append(GuestSummary(
            guest_id=row.guest_id,
            total_bookings=row.total_bookings,
            total_spent=float(row.total_spent or 0),
            favorite_category=favorite_category,
            last_booking_date=row.last_booking_date,
            persona_type=persona_type
        ))
    
    return guests


@router.get("/guests/{guest_id}", response_model=GuestProfile)
async def get_guest_profile(
    guest_id: str,
    upsell_limit: int = Query(10, ge=1, le=20, description="Number of upsell opportunities"),
    db: AsyncSession = Depends(get_db)
):
    """Get detailed guest profile with bookings, persona, and upsell opportunities."""
    # Get all bookings for this guest
    bookings_query = select(Booking, Service).join(
        Service, Booking.service_id == Service.id
    ).where(Booking.guest_id == guest_id).order_by(
        Booking.booking_date.desc() if Booking.booking_date else Booking.created_at.desc()
    )
    
    result = await db.execute(bookings_query)
    booking_rows = result.all()
    
    if not booking_rows:
        raise HTTPException(status_code=404, detail=f"Guest {guest_id} not found")
    
    # Build booking details
    booking_details = []
    services_booked = []
    total_spent = 0
    
    for booking, service in booking_rows:
        booking_details.append(BookingDetail(
            id=booking.id,
            booking_id=booking.booking_id,
            service_id=service.id,
            service_name=service.name,
            service_category=service.category,
            service_type=service.service_type,
            price=float(service.price) if service.price else None,
            booking_date=booking.booking_date,
            service_date=booking.service_date,
            created_at=booking.created_at
        ))
        services_booked.append(service.id)
        if service.price:
            total_spent += float(service.price)
    
    # Analyze persona
    persona = await _analyze_guest_persona(guest_id, booking_details, total_spent, db)
    
    # Generate upsell opportunities
    upsell_opportunities = await _generate_upsell_opportunities(
        guest_id, services_booked, persona, upsell_limit, db
    )
    
    # Get first and last booking dates
    first_booking = min(booking_details, key=lambda b: b.created_at)
    last_booking = max(booking_details, key=lambda b: b.created_at)
    
    return GuestProfile(
        guest_id=guest_id,
        bookings=booking_details,
        persona=persona,
        upsell_opportunities=upsell_opportunities,
        created_at=first_booking.created_at,
        last_activity=last_booking.booking_date or last_booking.created_at
    )


async def _analyze_guest_persona(
    guest_id: str,
    bookings: List[BookingDetail],
    total_spent: float,
    db: AsyncSession
) -> GuestPersona:
    """Analyze guest preferences and create persona."""
    if not bookings:
        return GuestPersona(
            guest_id=guest_id,
            total_bookings=0,
            total_spent=0,
            favorite_categories=[],
            preferred_service_types=[],
            preferred_locations=[],
            booking_frequency="None",
            interests=[],
            persona_type="New Guest"
        )
    
    # Count categories, types, locations
    categories = {}
    service_types = {}
    locations = {}
    prices = []
    
    for booking in bookings:
        if booking.service_category:
            categories[booking.service_category] = categories.get(booking.service_category, 0) + 1
        if booking.service_type:
            service_types[booking.service_type] = service_types.get(booking.service_type, 0) + 1
        if booking.price:
            prices.append(booking.price)
    
    # Get favorite categories (top 3)
    favorite_categories = sorted(categories.items(), key=lambda x: x[1], reverse=True)[:3]
    favorite_categories = [cat for cat, count in favorite_categories]
    
    # Get preferred service types
    preferred_types = sorted(service_types.items(), key=lambda x: x[1], reverse=True)[:3]
    preferred_types = [stype for stype, count in preferred_types]
    
    # Calculate price range preference
    price_range = None
    if prices:
        avg_price = sum(prices) / len(prices)
        if avg_price == 0:
            price_range = "complimentary"
        elif avg_price < 50:
            price_range = "budget"
        elif avg_price < 150:
            price_range = "mid-range"
        else:
            price_range = "premium"
    
    # Calculate booking frequency
    if len(bookings) == 1:
        booking_frequency = "Single Visit"
    elif len(bookings) < 5:
        booking_frequency = "Occasional"
    elif len(bookings) < 10:
        booking_frequency = "Regular"
    else:
        booking_frequency = "Frequent"
    
    # Determine interests based on categories
    interests = []
    category_mapping = {
        "Spa & Wellness": ["Wellness", "Relaxation", "Self-care"],
        "Dining": ["Food", "Culinary experiences", "Fine dining"],
        "Recreation": ["Activities", "Entertainment", "Fun"],
        "Transportation": ["Travel", "Convenience", "Mobility"]
    }
    
    for category in favorite_categories:
        if category in category_mapping:
            interests.extend(category_mapping[category])
    
    # Remove duplicates
    interests = list(set(interests))
    
    # Determine persona type
    persona_type = _determine_persona_type_from_data(favorite_categories, preferred_types, interests)
    
    # Get last booking date
    last_booking = max(bookings, key=lambda b: b.booking_date or b.created_at)
    last_booking_date = last_booking.booking_date or last_booking.created_at
    
    return GuestPersona(
        guest_id=guest_id,
        total_bookings=len(bookings),
        total_spent=total_spent,
        favorite_categories=favorite_categories,
        preferred_service_types=preferred_types,
        preferred_locations=[],  # Could be extracted from services if location data is available
        price_range_preference=price_range,
        booking_frequency=booking_frequency,
        last_booking_date=last_booking_date,
        interests=interests,
        persona_type=persona_type
    )


async def _generate_upsell_opportunities(
    guest_id: str,
    services_booked: List[UUID],
    persona: GuestPersona,
    limit: int,
    db: AsyncSession
) -> List[UpsellOpportunity]:
    """Generate upsell opportunities based on guest persona and booking history."""
    # Get services that match guest preferences but haven't been booked
    query = select(Service).where(
        ~Service.id.in_(services_booked) if services_booked else True
    )
    
    result = await db.execute(query)
    all_services = result.scalars().all()
    
    opportunities = []
    
    for service in all_services:
        match_factors = []
        confidence_score = 0.0
        
        # Match based on favorite categories
        if service.category in persona.favorite_categories:
            match_factors.append(f"Matches favorite category: {service.category}")
            confidence_score += 0.4
        
        # Match based on service type
        if service.service_type in persona.preferred_service_types:
            match_factors.append(f"Matches preferred type: {service.service_type}")
            confidence_score += 0.3
        
        # Match based on price range
        if persona.price_range_preference and service.price:
            service_price_range = None
            price = float(service.price)
            if price == 0:
                service_price_range = "complimentary"
            elif price < 50:
                service_price_range = "budget"
            elif price < 150:
                service_price_range = "mid-range"
            else:
                service_price_range = "premium"
            
            if service_price_range == persona.price_range_preference:
                match_factors.append(f"Matches price preference: {persona.price_range_preference}")
                confidence_score += 0.2
        
        # Recommend popular services
        if confidence_score > 0:
            # Get co-occurrence recommendations for any booked service
            if services_booked:
                try:
                    recs = await cooccurrence_recommender.get_recommendations(
                        db=db,
                        service_id=services_booked[0],
                        limit=20
                    )
                    for rec in recs:
                        if rec.id == service.id:
                            match_factors.append("Frequently booked with your services")
                            confidence_score += 0.1
                            break
                except:
                    pass
        
        # Only include opportunities with some match
        if confidence_score > 0.3:
            recommendation_reason = _generate_recommendation_reason(match_factors, persona)
            
            opportunities.append(UpsellOpportunity(
                service_id=service.id,
                service_name=service.name,
                service_category=service.category,
                service_type=service.service_type,
                location=service.location,
                price=float(service.price) if service.price else None,
                duration_minutes=service.duration_minutes,
                recommendation_reason=recommendation_reason,
                confidence_score=min(confidence_score, 1.0),
                match_factors=match_factors
            ))
    
    # Sort by confidence score and return top opportunities
    opportunities.sort(key=lambda x: x.confidence_score, reverse=True)
    return opportunities[:limit]


def _generate_recommendation_reason(match_factors: List[str], persona: GuestPersona) -> str:
    """Generate human-readable recommendation reason."""
    if not match_factors:
        return "Recommended based on your profile"
    
    primary_factor = match_factors[0]
    if len(match_factors) > 1:
        return f"{primary_factor}. Also: {', '.join(match_factors[1:2])}"
    return primary_factor


async def _determine_persona_type(guest_id: str, db: AsyncSession) -> Optional[str]:
    """Determine persona type for a guest (simplified version)."""
    query = select(Booking, Service).join(
        Service, Booking.service_id == Service.id
    ).where(Booking.guest_id == guest_id)
    
    result = await db.execute(query)
    rows = result.all()
    
    if not rows:
        return None
    
    categories = {}
    for booking, service in rows:
        if service.category:
            categories[service.category] = categories.get(service.category, 0) + 1
    
    return _determine_persona_type_from_data(
        list(categories.keys()),
        [],
        []
    )


def _determine_persona_type_from_data(
    categories: List[str],
    service_types: List[str],
    interests: List[str]
) -> str:
    """Determine persona type from guest data."""
    if not categories:
        return "New Guest"
    
    # Determine persona based on primary category
    primary_category = categories[0] if categories else None
    
    persona_mapping = {
        "Spa & Wellness": "Wellness Enthusiast",
        "Dining": "Food Connoisseur",
        "Recreation": "Adventure Seeker",
        "Transportation": "Travel Convenience Seeker"
    }
    
    if primary_category and primary_category in persona_mapping:
        return persona_mapping[primary_category]
    
    return "Valued Guest"


# ==================== Availability & Booking Endpoints ====================

@router.post("/availability/check", response_model=AvailabilityCheckResponse)
async def check_availability(
    request: AvailabilityCheckRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Check real-time availability for a service at a specific time.
    
    This endpoint checks if a service has available capacity for the requested
    number of guests at the specified time slot.
    """
    result = await availability_service.check_availability(
        db=db,
        service_id=request.service_id,
        start_time=request.start_time,
        end_time=request.end_time,
        number_of_guests=request.number_of_guests
    )
    
    # Stream availability check event
    await stream_service.log_availability_event(
        service_id=request.service_id,
        start_time=request.start_time,
        end_time=request.end_time,
        is_available=result.is_available,
        number_of_guests=request.number_of_guests
    )
    
    return result


@router.post("/availability/time-slots", response_model=TimeSlotResponse)
async def get_available_time_slots(
    request: TimeSlotRequest,
    slot_interval_minutes: int = Query(30, ge=15, le=120, description="Interval between time slots in minutes"),
    db: AsyncSession = Depends(get_db)
):
    """
    Get available time slots for a service on a specific date.
    
    Returns all available time slots that can accommodate the requested
    number of guests.
    """
    return await availability_service.get_available_time_slots(
        db=db,
        service_id=request.service_id,
        date=request.date,
        number_of_guests=request.number_of_guests,
        duration_minutes=request.duration_minutes,
        slot_interval_minutes=slot_interval_minutes
    )


@router.post("/bookings", response_model=AvailabilityBookingResponse, status_code=201)
async def create_booking(
    booking_data: AvailabilityBookingCreate,
    db: AsyncSession = Depends(get_db)
):
    """
    Create a new booking with time slot.
    
    This endpoint creates a booking and checks availability before confirming.
    If the service is not available, it returns an error.
    """
    # Check availability first
    availability = await availability_service.check_availability(
        db=db,
        service_id=booking_data.service_id,
        start_time=booking_data.start_time,
        end_time=booking_data.end_time,
        number_of_guests=booking_data.number_of_guests
    )
    
    if not availability.is_available:
        raise HTTPException(
            status_code=400,
            detail=f"Service not available: {availability.message}"
        )
    
    # Get service to calculate end_time if not provided
    result = await db.execute(
        select(Service).where(Service.id == booking_data.service_id)
    )
    service = result.scalar_one_or_none()
    
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")
    
    # Calculate end_time if not provided
    end_time = booking_data.end_time
    if end_time is None:
        if service.duration_minutes:
            end_time = booking_data.start_time + timedelta(minutes=service.duration_minutes)
        else:
            end_time = booking_data.start_time + timedelta(hours=1)
    
    # Generate booking_id if not provided
    booking_id = booking_data.booking_id
    if not booking_id:
        import uuid
        booking_id = f"BK-{uuid.uuid4().hex[:12].upper()}"
    
    # Create booking
    new_booking = Booking(
        booking_id=booking_id,
        service_id=booking_data.service_id,
        guest_id=booking_data.guest_id,
        booking_date=datetime.utcnow(),
        service_date=booking_data.start_time,  # For backward compatibility
        start_time=booking_data.start_time,
        end_time=end_time,
        number_of_guests=booking_data.number_of_guests,
        status="confirmed"
    )
    
    db.add(new_booking)
    await db.commit()
    await db.refresh(new_booking)
    
    # Invalidate cache
    await availability_service.invalidate_cache(
        booking_data.service_id,
        booking_data.start_time
    )
    
    # Stream booking event
    await stream_service.log_booking_event(
        booking_id=new_booking.booking_id,
        service_id=new_booking.service_id,
        guest_id=new_booking.guest_id,
        action="created",
        metadata={
            "start_time": booking_data.start_time.isoformat(),
            "end_time": end_time.isoformat(),
            "number_of_guests": booking_data.number_of_guests
        }
    )
    
    return AvailabilityBookingResponse(
        id=new_booking.id,
        booking_id=new_booking.booking_id,
        service_id=new_booking.service_id,
        guest_id=new_booking.guest_id,
        start_time=new_booking.start_time,
        end_time=new_booking.end_time,
        number_of_guests=new_booking.number_of_guests or 1,
        status=new_booking.status or "confirmed",
        created_at=new_booking.created_at
    )


@router.get("/bookings/{booking_id}", response_model=AvailabilityBookingResponse)
async def get_booking(
    booking_id: str,
    db: AsyncSession = Depends(get_db)
):
    """Get a booking by booking_id."""
    result = await db.execute(
        select(Booking).where(Booking.booking_id == booking_id)
    )
    booking = result.scalar_one_or_none()
    
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    
    return AvailabilityBookingResponse(
        id=booking.id,
        booking_id=booking.booking_id,
        service_id=booking.service_id,
        guest_id=booking.guest_id,
        start_time=booking.start_time or booking.service_date or booking.created_at,
        end_time=booking.end_time or (booking.start_time + timedelta(hours=1) if booking.start_time else booking.created_at),
        number_of_guests=booking.number_of_guests or 1,
        status=booking.status or "confirmed",
        created_at=booking.created_at
    )


@router.put("/bookings/{booking_id}", response_model=AvailabilityBookingResponse)
async def update_booking(
    booking_id: str,
    booking_update: AvailabilityBookingUpdate,
    db: AsyncSession = Depends(get_db)
):
    """Update a booking (e.g., change time slot, number of guests, or status)."""
    result = await db.execute(
        select(Booking).where(Booking.booking_id == booking_id)
    )
    booking = result.scalar_one_or_none()
    
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    
    # If updating time or guests, check availability
    if booking_update.start_time or booking_update.number_of_guests:
        new_start = booking_update.start_time or booking.start_time
        new_guests = booking_update.number_of_guests or booking.number_of_guests or 1
        
        if not new_start:
            raise HTTPException(
                status_code=400,
                detail="Cannot update booking: start_time is required"
            )
        
        # Calculate end_time if not provided
        if booking_update.end_time:
            new_end = booking_update.end_time
        elif booking_update.start_time:
            # If start_time changed, calculate end_time from service duration
            result = await db.execute(
                select(Service).where(Service.id == booking.service_id)
            )
            service = result.scalar_one_or_none()
            if service and service.duration_minutes:
                new_end = new_start + timedelta(minutes=service.duration_minutes)
            else:
                new_end = new_start + timedelta(hours=1)
        else:
            new_end = booking.end_time or (booking.start_time + timedelta(hours=1) if booking.start_time else datetime.utcnow() + timedelta(hours=1))
        
        # Check availability (excluding current booking)
        availability = await availability_service.check_availability(
            db=db,
            service_id=booking.service_id,
            start_time=new_start,
            end_time=new_end,
            number_of_guests=new_guests,
            exclude_booking_id=booking.id
        )
        
        if not availability.is_available:
            raise HTTPException(
                status_code=400,
                detail=f"Service not available: {availability.message}"
            )
    
    # Update booking fields
    if booking_update.start_time is not None:
        booking.start_time = booking_update.start_time
        booking.service_date = booking_update.start_time  # For backward compatibility
    if booking_update.end_time is not None:
        booking.end_time = booking_update.end_time
    if booking_update.number_of_guests is not None:
        booking.number_of_guests = booking_update.number_of_guests
    if booking_update.status is not None:
        booking.status = booking_update.status
    
    await db.commit()
    await db.refresh(booking)
    
    # Invalidate cache
    await availability_service.invalidate_cache(booking.service_id, booking.start_time)
    
    # Stream booking update event
    await stream_service.log_booking_event(
        booking_id=booking.booking_id,
        service_id=booking.service_id,
        guest_id=booking.guest_id,
        action="updated",
        metadata={
            "status": booking.status,
            "start_time": (booking.start_time or booking.service_date or datetime.utcnow()).isoformat() if booking.start_time or booking.service_date else None
        }
    )
    
    return AvailabilityBookingResponse(
        id=booking.id,
        booking_id=booking.booking_id,
        service_id=booking.service_id,
        guest_id=booking.guest_id,
        start_time=booking.start_time or booking.service_date or booking.created_at,
        end_time=booking.end_time or (booking.start_time + timedelta(hours=1) if booking.start_time else booking.created_at),
        number_of_guests=booking.number_of_guests or 1,
        status=booking.status or "confirmed",
        created_at=booking.created_at
    )


@router.delete("/bookings/{booking_id}", status_code=204)
async def cancel_booking(
    booking_id: str,
    db: AsyncSession = Depends(get_db)
):
    """Cancel a booking (soft delete by setting status to 'cancelled')."""
    result = await db.execute(
        select(Booking).where(Booking.booking_id == booking_id)
    )
    booking = result.scalar_one_or_none()
    
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    
    booking.status = "cancelled"
    await db.commit()
    
    # Invalidate cache
    await availability_service.invalidate_cache(booking.service_id, booking.start_time)
    
    # Stream booking cancellation event
    await stream_service.log_booking_event(
        booking_id=booking.booking_id,
        service_id=booking.service_id,
        guest_id=booking.guest_id,
        action="cancelled"
    )
    
    return


# ==================== Personalized Recommendations & Guest Preferences ====================

@router.post("/recommendations/personalized", response_model=PersonalizedRecommendationResponse)
async def get_personalized_recommendations(
    request: PersonalizedRecommendationRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Get personalized recommendations for a guest based on preferences, history, and context.
    
    This endpoint combines multiple signals for better personalization:
    - Guest preferences and explicit choices
    - Booking history and behavioral patterns
    - Context (time of day, occasion, etc.)
    - Service conversion rates
    - Loyalty tier boosts
    """
    recommendations = await personalized_recommender.get_personalized_recommendations(
        db=db,
        guest_id=request.guest_id,
        service_id=request.service_id,
        context=request.context,
        limit=request.limit
    )
    
    # Convert to dict format for response
    recommendations_dict = [
        {
            "id": rec.id,
            "name": rec.name,
            "score": rec.score,
            "category": rec.category,
            "service_type": rec.service_type,
            "description": rec.description,
            "location": rec.location,
            "price": rec.price,
            "duration_minutes": rec.duration_minutes,
            "availability_hours": rec.availability_hours
        }
        for rec in recommendations
    ]
    
    # Get bundle recommendations if viewing a specific service
    bundle_recommendations = None
    if request.service_id:
        bundles = await personalized_recommender.get_bundle_recommendations(
            db=db,
            guest_id=request.guest_id,
            base_service_id=request.service_id,
            limit=3
        )
        
        if bundles:
            bundle_recommendations = []
            # Get base service price for bundle calculation
            base_service_result = await db.execute(
                select(Service).where(Service.id == request.service_id)
            )
            base_service = base_service_result.scalar_one_or_none()
            base_price = float(base_service.price) if base_service and base_service.price else 0
            
            for rec, discount in bundles:
                rec_price = rec.price or 0
                original_total = base_price + rec_price
                bundle_price = original_total * (1 - discount)
                
                bundle_recommendations.append(BundleRecommendation(
                    service_id=rec.id,
                    service_name=rec.name,
                    category=rec.category,
                    service_type=rec.service_type,
                    price=rec.price,
                    bundle_discount_percent=discount,
                    original_total_price=original_total,
                    bundle_price=bundle_price
                ))
    
    # Log activity (recommendation shown)
    activity = GuestActivity(
        guest_id=request.guest_id,
        activity_type="recommendation_shown",
        service_id=request.service_id,
        activity_metadata={
            "method": "personalized",
            "context": request.context,
            "recommendation_count": len(recommendations)
        }
    )
    db.add(activity)
    
    # Log recommendation conversions (for tracking)
    for rec in recommendations:
        conversion = RecommendationConversion(
            guest_id=request.guest_id,
            recommended_service_id=rec.id,
            source_service_id=request.service_id,
            recommendation_method="personalized",
            shown_at=datetime.utcnow()
        )
        db.add(conversion)
    
    await db.commit()
    
    return PersonalizedRecommendationResponse(
        guest_id=request.guest_id,
        recommendations=recommendations_dict,
        method_used="personalized",
        total_recommendations=len(recommendations),
        context=request.context,
        bundle_recommendations=bundle_recommendations
    )


@router.post("/guests/{guest_id}/preferences", response_model=GuestPreferenceResponse, status_code=201)
async def create_or_update_guest_preferences(
    guest_id: str,
    preferences: GuestPreferenceCreate,
    db: AsyncSession = Depends(get_db)
):
    """Create or update guest preferences for personalization."""
    # Check if preferences already exist
    result = await db.execute(
        select(GuestPreference).where(GuestPreference.guest_id == guest_id)
    )
    existing = result.scalar_one_or_none()
    
    if existing:
        # Update existing
        if preferences.dietary_restrictions is not None:
            existing.dietary_restrictions = preferences.dietary_restrictions
        if preferences.preferred_categories is not None:
            existing.preferred_categories = preferences.preferred_categories
        if preferences.preferred_price_range is not None:
            existing.preferred_price_range = preferences.preferred_price_range
        if preferences.preferred_times is not None:
            existing.preferred_times = preferences.preferred_times
        if preferences.special_occasions is not None:
            existing.special_occasions = preferences.special_occasions
        if preferences.allergies is not None:
            existing.allergies = preferences.allergies
        if preferences.room_preferences is not None:
            existing.room_preferences = preferences.room_preferences
        if preferences.preferences is not None:
            existing.preferences = preferences.preferences
        if preferences.loyalty_tier is not None:
            existing.loyalty_tier = preferences.loyalty_tier
        existing.updated_at = datetime.utcnow()
        
        guest_pref = existing
    else:
        # Create new
        guest_pref = GuestPreference(
            guest_id=guest_id,
            dietary_restrictions=preferences.dietary_restrictions,
            preferred_categories=preferences.preferred_categories,
            preferred_price_range=preferences.preferred_price_range,
            preferred_times=preferences.preferred_times,
            special_occasions=preferences.special_occasions,
            allergies=preferences.allergies,
            room_preferences=preferences.room_preferences,
            preferences=preferences.preferences or {},
            loyalty_tier=preferences.loyalty_tier or "regular"
        )
        db.add(guest_pref)
    
    await db.commit()
    await db.refresh(guest_pref)
    
    return GuestPreferenceResponse(
        guest_id=guest_pref.guest_id,
        dietary_restrictions=guest_pref.dietary_restrictions,
        preferred_categories=guest_pref.preferred_categories,
        preferred_price_range=guest_pref.preferred_price_range,
        preferred_times=guest_pref.preferred_times,
        special_occasions=guest_pref.special_occasions,
        allergies=guest_pref.allergies,
        room_preferences=guest_pref.room_preferences,
        preferences=guest_pref.preferences,
        loyalty_tier=guest_pref.loyalty_tier or "regular",
        lifetime_value=float(guest_pref.lifetime_value or 0),
        created_at=guest_pref.created_at,
        updated_at=guest_pref.updated_at
    )


@router.get("/guests/{guest_id}/preferences", response_model=GuestPreferenceResponse)
async def get_guest_preferences(
    guest_id: str,
    db: AsyncSession = Depends(get_db)
):
    """Get guest preferences."""
    result = await db.execute(
        select(GuestPreference).where(GuestPreference.guest_id == guest_id)
    )
    guest_pref = result.scalar_one_or_none()
    
    if not guest_pref:
        raise HTTPException(status_code=404, detail=f"Preferences not found for guest {guest_id}")
    
    return GuestPreferenceResponse(
        guest_id=guest_pref.guest_id,
        dietary_restrictions=guest_pref.dietary_restrictions,
        preferred_categories=guest_pref.preferred_categories,
        preferred_price_range=guest_pref.preferred_price_range,
        preferred_times=guest_pref.preferred_times,
        special_occasions=guest_pref.special_occasions,
        allergies=guest_pref.allergies,
        room_preferences=guest_pref.room_preferences,
        preferences=guest_pref.preferences,
        loyalty_tier=guest_pref.loyalty_tier or "regular",
        lifetime_value=float(guest_pref.lifetime_value or 0),
        created_at=guest_pref.created_at,
        updated_at=guest_pref.updated_at
    )


@router.post("/guests/{guest_id}/activities")
async def log_guest_activity(
    guest_id: str,
    activity_type: str = Query(..., description="Activity type: view, search, cart_add, booking, etc."),
    service_id: Optional[UUID] = Query(None),
    metadata: Optional[dict] = None,
    db: AsyncSession = Depends(get_db)
):
    """Log guest activity for behavioral tracking and personalization."""
    activity = GuestActivity(
        guest_id=guest_id,
        activity_type=activity_type,
        service_id=service_id,
        activity_metadata=metadata or {}
    )
    db.add(activity)
    await db.commit()
    await db.refresh(activity)
    
    return {
        "id": activity.id,
        "guest_id": activity.guest_id,
        "activity_type": activity.activity_type,
        "service_id": str(activity.service_id) if activity.service_id else None,
        "created_at": activity.created_at
    }


@router.post("/recommendations/{recommendation_conversion_id}/conversion")
async def track_recommendation_conversion(
    recommendation_conversion_id: UUID,
    booking_id: Optional[str] = None,
    db: AsyncSession = Depends(get_db)
):
    """Track that a recommendation led to a booking (conversion)."""
    result = await db.execute(
        select(RecommendationConversion).where(
            RecommendationConversion.id == recommendation_conversion_id
        )
    )
    conversion = result.scalar_one_or_none()
    
    if not conversion:
        raise HTTPException(status_code=404, detail="Recommendation conversion not found")
    
    if conversion.booked_at:
        # Already converted
        return {"message": "Already converted", "conversion": conversion.id}
    
    # Mark as converted
    conversion.booked_at = datetime.utcnow()
    conversion.booking_id = booking_id
    
    # Calculate conversion time
    if conversion.shown_at:
        time_diff = conversion.booked_at - conversion.shown_at
        conversion.conversion_time_hours = time_diff.total_seconds() / 3600
    
    await db.commit()
    await db.refresh(conversion)
    
    return {
        "id": conversion.id,
        "converted": True,
        "booked_at": conversion.booked_at,
        "conversion_time_hours": float(conversion.conversion_time_hours) if conversion.conversion_time_hours else None
    }


@router.get("/guests/{guest_id}/recommendation-stats")
async def get_guest_recommendation_stats(
    guest_id: str,
    db: AsyncSession = Depends(get_db)
):
    """Get statistics about recommendations shown to and converted by a guest."""
    # Total recommendations shown
    total_shown = await db.execute(
        select(func.count(RecommendationConversion.id)).where(
            RecommendationConversion.guest_id == guest_id
        )
    )
    total = total_shown.scalar() or 0
    
    # Total conversions
    total_converted = await db.execute(
        select(func.count(RecommendationConversion.id)).where(
            RecommendationConversion.guest_id == guest_id,
            RecommendationConversion.booked_at.isnot(None)
        )
    )
    converted = total_converted.scalar() or 0
    
    # Conversion rate
    conversion_rate = (converted / total * 100) if total > 0 else 0
    
    # Average conversion time
    avg_time = await db.execute(
        select(func.avg(RecommendationConversion.conversion_time_hours)).where(
            RecommendationConversion.guest_id == guest_id,
            RecommendationConversion.conversion_time_hours.isnot(None)
        )
    )
    avg_conversion_hours = avg_time.scalar()
    
    # Most effective recommendation method
    method_stats = await db.execute(
        select(
            RecommendationConversion.recommendation_method,
            func.count(RecommendationConversion.id).label("total"),
            func.sum(cast(RecommendationConversion.booked_at.isnot(None), Integer)).label("converted")
        ).where(
            RecommendationConversion.guest_id == guest_id
        ).group_by(RecommendationConversion.recommendation_method)
    )
    methods = method_stats.all()
    
    return {
        "guest_id": guest_id,
        "total_recommendations_shown": total,
        "total_conversions": converted,
        "conversion_rate_percent": round(conversion_rate, 2),
        "average_conversion_time_hours": round(float(avg_conversion_hours), 2) if avg_conversion_hours else None,
        "method_effectiveness": [
            {
                "method": method,
                "total_shown": count,
                "converted": conv,
                "conversion_rate": round((conv / count * 100) if count > 0 else 0, 2)
            }
            for method, count, conv in methods
        ]
    }


# ==================== Redis Stream Management Endpoints ====================

@router.get("/streams/info/{stream_name}")
async def get_stream_info(
    stream_name: str,
):
    """Get detailed information about a Redis stream."""
    try:
        info = await stream_service.get_stream_info(stream_name)
        return {"stream": stream_name, "info": info}
    except Exception as e:
        raise HTTPException(status_code=404, detail=f"Stream not found or error: {str(e)}")


@router.get("/streams/{stream_name}/events")
async def read_stream_events(
    stream_name: str,
    count: int = Query(100, ge=1, le=1000, description="Number of events to read"),
    start_id: str = Query("-", description="Start ID (use '-' for beginning, '0' for all)"),
    end_id: str = Query("+", description="End ID (use '+' for end)"),
    latest: bool = Query(False, description="Get latest events instead of range")
):
    """Read events from a Redis stream."""
    try:
        if latest:
            events = await stream_service.read_latest_events(stream_name, count=count)
        else:
            events = await stream_service.read_events(
                stream_name,
                count=count,
                start_id=start_id,
                end_id=end_id
            )
        return {
            "stream": stream_name,
            "count": len(events),
            "events": events
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Error reading stream: {str(e)}")


@router.get("/streams/{stream_name}/groups")
async def get_stream_groups(stream_name: str):
    """Get all consumer groups for a stream."""
    try:
        groups = await stream_service.get_consumer_groups(stream_name)
        return {
            "stream": stream_name,
            "groups": groups
        }
    except Exception as e:
        raise HTTPException(status_code=404, detail=f"Stream not found: {str(e)}")


@router.post("/streams/{stream_name}/groups/{group_name}")
async def create_stream_group(
    stream_name: str,
    group_name: str,
    start_id: str = Query("0", description="Starting ID ('0' for all, '$' for new only)")
):
    """Create a consumer group for a stream."""
    try:
        created = await stream_service.create_consumer_group(
            stream_name=stream_name,
            group_name=group_name,
            start_id=start_id
        )
        return {
            "stream": stream_name,
            "group": group_name,
            "created": created,
            "message": "Group created" if created else "Group already exists"
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Error creating group: {str(e)}")


@router.delete("/streams/{stream_name}/groups/{group_name}")
async def delete_stream_group(
    stream_name: str,
    group_name: str
):
    """Delete a consumer group."""
    try:
        await stream_service.delete_consumer_group(stream_name, group_name)
        return {
            "stream": stream_name,
            "group": group_name,
            "deleted": True
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Error deleting group: {str(e)}")


@router.get("/streams/{stream_name}/groups/{group_name}/consumers")
async def get_group_consumers(
    stream_name: str,
    group_name: str
):
    """Get all consumers in a consumer group."""
    try:
        consumers = await stream_service.get_consumers(stream_name, group_name)
        return {
            "stream": stream_name,
            "group": group_name,
            "consumers": consumers
        }
    except Exception as e:
        raise HTTPException(status_code=404, detail=f"Error getting consumers: {str(e)}")


@router.get("/streams/{stream_name}/groups/{group_name}/pending")
async def get_pending_messages(
    stream_name: str,
    group_name: str,
    consumer_name: Optional[str] = Query(None, description="Filter by consumer name"),
    min_idle_ms: int = Query(0, ge=0, description="Minimum idle time in milliseconds"),
    count: int = Query(100, ge=1, le=1000, description="Maximum number of messages")
):
    """Get pending messages for a consumer group."""
    try:
        pending = await stream_service.read_pending(
            stream_name=stream_name,
            group_name=group_name,
            consumer_name=consumer_name,
            min_idle_time_ms=min_idle_ms,
            count=count
        )
        return {
            "stream": stream_name,
            "group": group_name,
            "pending_count": len(pending),
            "messages": pending
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Error reading pending messages: {str(e)}")


@router.post("/streams/{stream_name}/groups/{group_name}/ack/{event_id}")
async def acknowledge_message(
    stream_name: str,
    group_name: str,
    event_id: str
):
    """Acknowledge a message has been processed."""
    try:
        acked = await stream_service.acknowledge_event(
            stream_name=stream_name,
            group_name=group_name,
            event_id=event_id
        )
        return {
            "stream": stream_name,
            "group": group_name,
            "event_id": event_id,
            "acknowledged": acked
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Error acknowledging message: {str(e)}")


@router.post("/streams/{stream_name}/trim")
async def trim_stream_endpoint(
    stream_name: str,
    maxlen: int = Query(1000, ge=1, description="Maximum length after trimming"),
    approximate: bool = Query(True, description="Use approximate trimming (faster)")
):
    """Trim a stream to a maximum length."""
    try:
        removed = await stream_service.trim_stream(
            stream_name=stream_name,
            maxlen=maxlen,
            approximate=approximate
        )
        return {
            "stream": stream_name,
            "maxlen": maxlen,
            "entries_removed": removed
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Error trimming stream: {str(e)}")


@router.get("/streams/stats")
async def get_all_streams_stats():
    """Get statistics for all configured streams."""
    streams = [
        stream_service.STREAM_RECOMMENDATION_EVENTS,
        stream_service.STREAM_BOOKING_EVENTS,
        stream_service.STREAM_AVAILABILITY_EVENTS,
        stream_service.STREAM_USER_ACTIVITY
    ]
    
    stats = {}
    for stream_name in streams:
        try:
            info = await stream_service.get_stream_info(stream_name)
            groups = await stream_service.get_consumer_groups(stream_name)
            stats[stream_name] = {
                "length": info.get("length", 0),
                "first_entry": info.get("first-entry", None),
                "last_entry": info.get("last-entry", None),
                "groups": len(groups)
            }
        except Exception:
            # Stream doesn't exist yet
            stats[stream_name] = {
                "length": 0,
                "first_entry": None,
                "last_entry": None,
                "groups": 0,
                "status": "empty"
            }
    
    return {"streams": stats}

