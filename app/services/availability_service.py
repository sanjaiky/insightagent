"""Real-time availability service with capacity management and time slot booking."""
from datetime import datetime, timedelta, time as dt_time
from typing import List, Optional, Tuple
from uuid import UUID
import redis.asyncio as redis
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_

from app.db.models import Service, Booking
from app.redis_client import get_redis
from app.models.availability import TimeSlot, AvailabilityCheckResponse, TimeSlotResponse


class AvailabilityService:
    """Service for managing real-time availability, capacity, and time slots."""
    
    CACHE_TTL = 300  # 5 minutes cache TTL
    DEFAULT_SLOT_INTERVAL = 30  # Default 30-minute intervals
    
    def __init__(self):
        self._redis: Optional[redis.Redis] = None
    
    async def _get_redis(self) -> redis.Redis:
        """Get Redis client."""
        if self._redis is None:
            self._redis = await get_redis()
        return self._redis
    
    def _parse_availability_hours(self, availability_hours: Optional[str]) -> Optional[Tuple[dt_time, dt_time]]:
        """Parse availability hours string (e.g., '9:00-21:00', '24/7') into time range."""
        if not availability_hours:
            return None
        
        if availability_hours.strip().upper() == "24/7":
            return (dt_time(0, 0), dt_time(23, 59))
        
        try:
            parts = availability_hours.split("-")
            if len(parts) != 2:
                return None
            
            start_str = parts[0].strip()
            end_str = parts[1].strip()
            
            start_time = datetime.strptime(start_str, "%H:%M").time()
            end_time = datetime.strptime(end_str, "%H:%M").time()
            
            return (start_time, end_time)
        except (ValueError, AttributeError):
            return None
    
    def _is_time_in_range(self, check_time: datetime, start_time: dt_time, end_time: dt_time) -> bool:
        """Check if a datetime is within the availability time range."""
        check_time_only = check_time.time()
        if start_time <= end_time:
            return start_time <= check_time_only <= end_time
        else:  # Overnight range (e.g., 22:00-06:00)
            return check_time_only >= start_time or check_time_only <= end_time
    
    async def check_availability(
        self,
        db: AsyncSession,
        service_id: UUID,
        start_time: datetime,
        end_time: Optional[datetime],
        number_of_guests: int = 1,
        exclude_booking_id: Optional[UUID] = None
    ) -> AvailabilityCheckResponse:
        """
        Check real-time availability for a service at a specific time.
        
        Args:
            db: Database session
            service_id: Service ID
            start_time: Requested start time
            end_time: Requested end time (if None, calculated from service duration)
            number_of_guests: Number of guests
            
        Returns:
            AvailabilityCheckResponse with availability status
        """
        # Get service details
        result = await db.execute(
            select(Service).where(Service.id == service_id)
        )
        service = result.scalar_one_or_none()
        
        if not service:
            return AvailabilityCheckResponse(
                service_id=service_id,
                is_available=False,
                available_capacity=0,
                requested_guests=number_of_guests,
                start_time=start_time,
                end_time=end_time or start_time,
                message="Service not found"
            )
        
        # Calculate end_time if not provided
        if end_time is None:
            if service.duration_minutes:
                end_time = start_time + timedelta(minutes=service.duration_minutes)
            else:
                # Default to 1 hour if no duration specified
                end_time = start_time + timedelta(hours=1)
        
        # Check availability hours
        availability_range = self._parse_availability_hours(service.availability_hours)
        if availability_range:
            start_avail, end_avail = availability_range
            if not self._is_time_in_range(start_time, start_avail, end_avail):
                return AvailabilityCheckResponse(
                    service_id=service_id,
                    is_available=False,
                    available_capacity=0,
                    requested_guests=number_of_guests,
                    start_time=start_time,
                    end_time=end_time,
                    message=f"Service not available at this time. Available hours: {service.availability_hours}"
                )
        
        # Check capacity
        if service.capacity is None:
            # Unlimited capacity
            return AvailabilityCheckResponse(
                service_id=service_id,
                is_available=True,
                available_capacity=999999,  # Represent unlimited
                requested_guests=number_of_guests,
                start_time=start_time,
                end_time=end_time,
                message="Available"
            )
        
        # Check for overlapping bookings
        overlapping_bookings = await self._get_overlapping_bookings(
            db, service_id, start_time, end_time, exclude_booking_id
        )
        
        # Calculate booked capacity
        booked_capacity = sum(
            booking.number_of_guests or 1 
            for booking in overlapping_bookings
            if booking.status != "cancelled"
        )
        
        available_capacity = service.capacity - booked_capacity
        
        is_available = available_capacity >= number_of_guests
        
        return AvailabilityCheckResponse(
            service_id=service_id,
            is_available=is_available,
            available_capacity=available_capacity,
            requested_guests=number_of_guests,
            start_time=start_time,
            end_time=end_time,
            message="Available" if is_available else f"Only {available_capacity} spots available"
        )
    
    async def _get_overlapping_bookings(
        self,
        db: AsyncSession,
        service_id: UUID,
        start_time: datetime,
        end_time: datetime,
        exclude_booking_id: Optional[UUID] = None
    ) -> List[Booking]:
        """Get all bookings that overlap with the given time range."""
        # Query for bookings that overlap:
        # - Booking starts before requested end_time AND ends after requested start_time
        conditions = [
            Booking.service_id == service_id,
            or_(
                # Booking has time slot info
                and_(
                    Booking.start_time.isnot(None),
                    Booking.end_time.isnot(None),
                    Booking.start_time < end_time,
                    Booking.end_time > start_time
                ),
                # Fallback: use service_date if time slots not set (backward compatibility)
                and_(
                    Booking.start_time.is_(None),
                    Booking.service_date.isnot(None),
                    Booking.service_date >= start_time.replace(hour=0, minute=0, second=0),
                    Booking.service_date < end_time.replace(hour=23, minute=59, second=59)
                )
            )
        ]
        
        # Exclude a specific booking (useful when updating)
        if exclude_booking_id:
            conditions.append(Booking.id != exclude_booking_id)
        
        query = select(Booking).where(and_(*conditions))
        
        result = await db.execute(query)
        return list(result.scalars().all())
    
    async def get_available_time_slots(
        self,
        db: AsyncSession,
        service_id: UUID,
        date: datetime,
        number_of_guests: int = 1,
        duration_minutes: Optional[int] = None,
        slot_interval_minutes: int = 30
    ) -> TimeSlotResponse:
        """
        Get available time slots for a service on a specific date.
        
        Args:
            db: Database session
            service_id: Service ID
            date: Date to check (time will be ignored)
            number_of_guests: Number of guests
            duration_minutes: Override service duration
            slot_interval_minutes: Interval between time slots (default 30 minutes)
            
        Returns:
            TimeSlotResponse with available time slots
        """
        # Get service details
        result = await db.execute(
            select(Service).where(Service.id == service_id)
        )
        service = result.scalar_one_or_none()
        
        if not service:
            return TimeSlotResponse(
                service_id=service_id,
                date=date,
                time_slots=[],
                total_available=0
            )
        
        # Determine duration
        duration = duration_minutes or service.duration_minutes or 60
        
        # Parse availability hours
        availability_range = self._parse_availability_hours(service.availability_hours)
        if not availability_range:
            # Default to 9 AM - 9 PM if not specified
            availability_range = (dt_time(9, 0), dt_time(21, 0))
        
        start_avail, end_avail = availability_range
        
        # Generate time slots for the day
        date_start = date.replace(hour=start_avail.hour, minute=start_avail.minute, second=0, microsecond=0)
        date_end = date.replace(hour=end_avail.hour, minute=end_avail.minute, second=0, microsecond=0)
        
        # If end time is before start time (overnight), adjust
        if end_avail < start_avail:
            date_end = date_end + timedelta(days=1)
        
        # Get all bookings for this date
        day_start = date.replace(hour=0, minute=0, second=0, microsecond=0)
        day_end = date.replace(hour=23, minute=59, second=59, microsecond=999999)
        
        bookings_query = select(Booking).where(
            and_(
                Booking.service_id == service_id,
                or_(
                    # Bookings with time slots
                    and_(
                        Booking.start_time.isnot(None),
                        Booking.start_time >= day_start,
                        Booking.start_time <= day_end
                    ),
                    # Fallback to service_date
                    and_(
                        Booking.start_time.is_(None),
                        Booking.service_date.isnot(None),
                        Booking.service_date >= day_start,
                        Booking.service_date <= day_end
                    )
                ),
                Booking.status != "cancelled"
            )
        )
        
        bookings_result = await db.execute(bookings_query)
        bookings = list(bookings_result.scalars().all())
        
        # Build a map of time slots to booked capacity
        slot_bookings = {}  # (start, end) -> booked_capacity
        
        for booking in bookings:
            if booking.start_time and booking.end_time:
                slot_key = (booking.start_time, booking.end_time)
            elif booking.service_date:
                # Estimate from service duration
                slot_start = booking.service_date
                slot_end = slot_start + timedelta(minutes=duration)
                slot_key = (slot_start, slot_end)
            else:
                continue
            
            booked = booking.number_of_guests or 1
            if slot_key in slot_bookings:
                slot_bookings[slot_key] += booked
            else:
                slot_bookings[slot_key] = booked
        
        # Generate available time slots
        available_slots = []
        current_time = date_start
        
        while current_time + timedelta(minutes=duration) <= date_end:
            slot_start = current_time
            slot_end = current_time + timedelta(minutes=duration)
            
            # Check if this slot overlaps with any booking
            booked_capacity = 0
            for (book_start, book_end), booked in slot_bookings.items():
                if slot_start < book_end and slot_end > book_start:
                    booked_capacity += booked
            
            # Calculate available capacity
            total_capacity = service.capacity if service.capacity else 999999
            available_capacity = total_capacity - booked_capacity
            
            # Only include slots with enough capacity
            if available_capacity >= number_of_guests:
                available_slots.append(TimeSlot(
                    start_time=slot_start,
                    end_time=slot_end,
                    available_capacity=available_capacity,
                    total_capacity=service.capacity
                ))
            
            current_time += timedelta(minutes=slot_interval_minutes)
        
        return TimeSlotResponse(
            service_id=service_id,
            date=date,
            time_slots=available_slots,
            total_available=len(available_slots)
        )
    
    async def invalidate_cache(self, service_id: UUID, date: Optional[datetime] = None):
        """Invalidate availability cache for a service."""
        redis_client = await self._get_redis()
        
        if date:
            # Invalidate specific date
            cache_key = f"availability:{service_id}:{date.date().isoformat()}"
            await redis_client.delete(cache_key)
        else:
            # Invalidate all dates for this service
            pattern = f"availability:{service_id}:*"
            keys = await redis_client.keys(pattern)
            if keys:
                await redis_client.delete(*keys)


# Global instance
availability_service = AvailabilityService()
