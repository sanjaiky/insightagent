# Real-Time Availability Features

This document describes the new real-time availability, capacity management, and time slot booking features.

## Overview

The system now supports:
- **Real-time availability checking** - Check if a service is available at a specific time
- **Capacity management** - Track and enforce service capacity limits
- **Time slot booking** - Book specific time slots with start and end times
- **Availability queries** - Get all available time slots for a date

## Database Changes

### New Booking Fields
- `start_time` - Start time of the booking slot
- `end_time` - End time of the booking slot  
- `number_of_guests` - Number of guests (for capacity management)
- `status` - Booking status (confirmed, cancelled, completed)

### Indexes
- Index on `start_time` for fast time-based queries
- Index on `end_time` for fast time-based queries
- Composite index on `(service_id, start_time, end_time)` for availability queries

## API Endpoints

### 1. Check Availability
**POST** `/api/availability/check`

Check if a service is available at a specific time.

**Request:**
```json
{
  "service_id": "uuid",
  "start_time": "2024-01-15T14:00:00Z",
  "end_time": "2024-01-15T15:00:00Z",  // Optional, calculated from duration if not provided
  "number_of_guests": 2
}
```

**Response:**
```json
{
  "service_id": "uuid",
  "is_available": true,
  "available_capacity": 8,
  "requested_guests": 2,
  "start_time": "2024-01-15T14:00:00Z",
  "end_time": "2024-01-15T15:00:00Z",
  "message": "Available"
}
```

### 2. Get Available Time Slots
**POST** `/api/availability/time-slots`

Get all available time slots for a service on a specific date.

**Request:**
```json
{
  "service_id": "uuid",
  "date": "2024-01-15T00:00:00Z",  // Date to check (time ignored)
  "number_of_guests": 2,
  "duration_minutes": 60  // Optional, overrides service duration
}
```

**Query Parameters:**
- `slot_interval_minutes` (default: 30) - Interval between time slots

**Response:**
```json
{
  "service_id": "uuid",
  "date": "2024-01-15T00:00:00Z",
  "time_slots": [
    {
      "start_time": "2024-01-15T09:00:00Z",
      "end_time": "2024-01-15T10:00:00Z",
      "available_capacity": 10,
      "total_capacity": 12
    },
    {
      "start_time": "2024-01-15T10:00:00Z",
      "end_time": "2024-01-15T11:00:00Z",
      "available_capacity": 8,
      "total_capacity": 12
    }
  ],
  "total_available": 2
}
```

### 3. Create Booking
**POST** `/api/bookings`

Create a new booking with time slot. Automatically checks availability before creating.

**Request:**
```json
{
  "service_id": "uuid",
  "guest_id": "GUEST-1234",  // Optional
  "start_time": "2024-01-15T14:00:00Z",
  "end_time": "2024-01-15T15:00:00Z",  // Optional, calculated from duration
  "number_of_guests": 2,
  "booking_id": "BK-ABC123"  // Optional, auto-generated if not provided
}
```

**Response:**
```json
{
  "id": "uuid",
  "booking_id": "BK-ABC123",
  "service_id": "uuid",
  "guest_id": "GUEST-1234",
  "start_time": "2024-01-15T14:00:00Z",
  "end_time": "2024-01-15T15:00:00Z",
  "number_of_guests": 2,
  "status": "confirmed",
  "created_at": "2024-01-15T10:00:00Z"
}
```

### 4. Get Booking
**GET** `/api/bookings/{booking_id}`

Get booking details by booking ID.

### 5. Update Booking
**PUT** `/api/bookings/{booking_id}`

Update a booking (change time slot, number of guests, or status).

**Request:**
```json
{
  "start_time": "2024-01-15T15:00:00Z",  // Optional
  "end_time": "2024-01-15T16:00:00Z",  // Optional
  "number_of_guests": 3,  // Optional
  "status": "confirmed"  // Optional: confirmed, cancelled, completed
}
```

### 6. Cancel Booking
**DELETE** `/api/bookings/{booking_id}`

Cancel a booking (soft delete - sets status to 'cancelled').

## Features

### Capacity Management
- Services with `capacity` set will enforce capacity limits
- Services with `capacity = NULL` are treated as unlimited
- Bookings track `number_of_guests` to calculate total capacity usage

### Availability Hours
- Services can specify `availability_hours` (e.g., "9:00-21:00", "24/7")
- The system checks if requested times fall within availability hours
- Supports overnight ranges (e.g., "22:00-06:00")

### Time Slot Generation
- Automatically generates time slots based on:
  - Service availability hours
  - Service duration
  - Existing bookings
  - Requested number of guests
- Configurable slot interval (default: 30 minutes)

### Real-Time Checking
- Checks for overlapping bookings
- Calculates available capacity in real-time
- Validates against service capacity limits
- Respects service availability hours

## Migration

Before using these features, run the database migration using Alembic:

```bash
# Apply all pending migrations
alembic upgrade head

# Or apply the specific migration
alembic upgrade 6775b223ed10
```

### Alembic Commands

This project uses Alembic for database migrations. Common commands:

- **Apply migrations:** `alembic upgrade head`
- **Rollback:** `alembic downgrade -1`
- **Check current version:** `alembic current`
- **View history:** `alembic history`
- **Create new migration:** `alembic revision --autogenerate -m "description"`

See `app/db/migrations/README.md` for more details.

## Example Usage

### Check if a spa appointment is available:
```python
import requests
from datetime import datetime

response = requests.post(
    "http://localhost:8000/api/availability/check",
    json={
        "service_id": "spa-service-uuid",
        "start_time": "2024-01-15T14:00:00Z",
        "number_of_guests": 1
    }
)

if response.json()["is_available"]:
    print("Service is available!")
```

### Get all available time slots for a day:
```python
response = requests.post(
    "http://localhost:8000/api/availability/time-slots",
    json={
        "service_id": "spa-service-uuid",
        "date": "2024-01-15T00:00:00Z",
        "number_of_guests": 2
    },
    params={"slot_interval_minutes": 30}
)

slots = response.json()["time_slots"]
for slot in slots:
    print(f"Available: {slot['start_time']} - {slot['end_time']}")
```

### Book a time slot:
```python
response = requests.post(
    "http://localhost:8000/api/bookings",
    json={
        "service_id": "spa-service-uuid",
        "guest_id": "GUEST-1234",
        "start_time": "2024-01-15T14:00:00Z",
        "number_of_guests": 2
    }
)

booking = response.json()
print(f"Booking confirmed: {booking['booking_id']}")
```

## Impact

These features provide:
- **Better guest experience** - Guests can see real-time availability and book specific time slots
- **Capacity management** - Prevent overbooking and optimize resource utilization
- **Operational efficiency** - Automated availability checking reduces manual coordination
- **Data insights** - Track booking patterns and capacity utilization
