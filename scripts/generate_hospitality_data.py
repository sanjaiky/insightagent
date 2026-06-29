"""Generate sample data for hospitality recommendation engine."""
import asyncio
import sys
import os

# Add /app to Python path for Docker container
if '/app' not in sys.path:
    sys.path.insert(0, '/app')

import asyncpg
import random
from uuid import uuid4
from datetime import datetime, timedelta
from app.config import settings
from app.services.embedding_service import embedding_service


# Hospitality service categories
CATEGORIES = [
    "Spa & Wellness",
    "Dining",
    "Recreation",
    "Transportation",
    "Entertainment",
    "Business Services",
    "Room Services",
    "Local Experiences"
]

# Service types
SERVICE_TYPES = ["Amenity", "Experience", "Add-on", "Package"]

# Locations
LOCATIONS = [
    "On-site", "Pool Area", "Spa Wing", "Main Lobby", 
    "Restaurant", "Fitness Center", "Rooftop", "Beach",
    "Off-site", "City Center", "Airport"
]

# Sample services by category
SERVICES = {
    "Spa & Wellness": [
        ("Swedish Massage", "Relaxing full-body massage", 120, 80),
        ("Deep Tissue Massage", "Therapeutic deep tissue massage", 90, 100),
        ("Facial Treatment", "Rejuvenating facial with premium products", 60, 75),
        ("Hot Stone Massage", "Therapeutic hot stone massage", 90, 120),
        ("Couples Massage", "Romantic couples massage package", 90, 200),
        ("Sauna Access", "Access to hotel sauna facilities", 0, None),
        ("Steam Room", "Access to steam room", 0, None),
        ("Yoga Class", "Morning yoga session", 60, 25),
        ("Meditation Session", "Guided meditation", 30, 20),
    ],
    "Dining": [
        ("Breakfast Buffet", "Extensive breakfast buffet", 0, 35),
        ("Room Service", "In-room dining service", 0, 25),
        ("Fine Dining Restaurant", "Upscale restaurant reservation", 120, 85),
        ("Poolside Bar", "Poolside drinks and snacks", 0, 15),
        ("Wine Tasting", "Curated wine tasting experience", 90, 60),
        ("Chef's Table", "Exclusive chef's table experience", 180, 150),
        ("Late Night Dining", "Late night menu available", 0, 30),
        ("Private Dining", "Private dining room reservation", 120, 200),
    ],
    "Recreation": [
        ("Pool Access", "Access to hotel pool", 0, None),
        ("Fitness Center", "24/7 fitness center access", 0, None),
        ("Tennis Court", "Tennis court reservation", 60, 40),
        ("Golf Course", "Golf course access", 240, 120),
        ("Beach Access", "Private beach access", 0, None),
        ("Water Sports", "Water sports equipment rental", 120, 75),
        ("Bike Rental", "Bicycle rental for city exploration", 0, 30),
        ("Guided Hiking", "Guided hiking tour", 180, 80),
    ],
    "Transportation": [
        ("Airport Shuttle", "Complimentary airport shuttle", 0, None),
        ("Airport Transfer", "Private airport transfer", 0, 50),
        ("Car Rental", "Car rental service", 0, 80),
        ("City Tour", "Guided city tour", 240, 60),
        ("Limousine Service", "Premium limousine service", 0, 150),
    ],
    "Entertainment": [
        ("Live Music", "Evening live music performance", 120, 0),
        ("Casino Access", "Hotel casino access", 0, None),
        ("Movie Night", "Outdoor movie screening", 120, 0),
        ("Cultural Show", "Local cultural performance", 90, 45),
        ("Nightclub Entry", "VIP nightclub entry", 0, 40),
    ],
    "Business Services": [
        ("Conference Room", "Conference room rental", 240, 200),
        ("Business Center", "Business center access", 0, None),
        ("Printing Services", "Document printing services", 0, 10),
        ("Meeting Equipment", "AV equipment rental", 0, 50),
        ("Video Conferencing", "Video conferencing setup", 60, 75),
    ],
    "Room Services": [
        ("Late Checkout", "Extended checkout time", 0, 50),
        ("Early Check-in", "Early check-in service", 0, 30),
        ("Room Upgrade", "Room upgrade to higher category", 0, 100),
        ("Minibar Refill", "Minibar restocking", 0, 25),
        ("Laundry Service", "Same-day laundry service", 0, 40),
        ("Pet-Friendly Room", "Pet accommodation", 0, 50),
    ],
    "Local Experiences": [
        ("City Walking Tour", "Guided city walking tour", 180, 45),
        ("Cooking Class", "Local cooking class experience", 120, 80),
        ("Vineyard Tour", "Wine vineyard tour", 240, 100),
        ("Historical Sites Tour", "Historical landmarks tour", 180, 55),
        ("Shopping Tour", "Guided shopping experience", 180, 60),
        ("Sunset Cruise", "Evening sunset cruise", 120, 90),
    ]
}

AVAILABILITY_HOURS = [
    "24/7",
    "6:00-22:00",
    "8:00-20:00",
    "9:00-21:00",
    "10:00-18:00",
    "12:00-23:00",
    "18:00-02:00",
]


def generate_service_data(category: str) -> tuple:
    """Generate service data for a category."""
    services = SERVICES.get(category, [])
    if not services:
        return None
    
    name, description, duration, price = random.choice(services)
    service_type = random.choice(SERVICE_TYPES)
    location = random.choice(LOCATIONS)
    
    # Set availability based on service type
    if duration == 0 and price is None:
        availability = "24/7"
    else:
        availability = random.choice(AVAILABILITY_HOURS)
    
    return name, description, category, service_type, location, price, duration, availability


async def generate_services(conn, num_services: int = 500):
    """Generate sample hospitality services."""
    print(f"Generating {num_services} services...")
    
    services = []
    for i in range(num_services):
        category = random.choice(CATEGORIES)
        service_data = generate_service_data(category)
        
        if not service_data:
            continue
            
        name, description, category, service_type, location, price, duration, availability = service_data
        service_id = uuid4()
        
        # Generate embedding
        embedding = embedding_service.generate_service_embedding(
            name=name,
            description=description,
            category=category,
            service_type=service_type,
            location=location,
            price=price if price else 0,
            duration_minutes=duration if duration else None,
            availability_hours=availability
        )
        
        services.append({
            "id": service_id,
            "name": name,
            "description": description,
            "category": category,
            "service_type": service_type,
            "location": location,
            "price": price if price else 0,
            "duration_minutes": duration if duration else None,
            "availability_hours": availability,
            "embedding": embedding
        })
        
        if (i + 1) % 50 == 0:
            print(f"Generated {i + 1} services...")
    
    # Insert services in batches
    print("Inserting services into database...")
    batch_size = 50
    for i in range(0, len(services), batch_size):
        batch = services[i:i + batch_size]
        
        for s in batch:
            embedding_str = "[" + ",".join(map(str, s["embedding"])) + "]"
            await conn.execute("""
                INSERT INTO services (
                    id, name, description, category, service_type, location, 
                    price, duration_minutes, availability_hours, embedding
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10::vector)
            """, 
                str(s["id"]),
                s["name"],
                s["description"],
                s["category"],
                s["service_type"],
                s["location"],
                s["price"],
                s["duration_minutes"],
                s["availability_hours"],
                embedding_str
            )
        
        if (i + batch_size) % 200 == 0:
            print(f"Inserted {min(i + batch_size, len(services))} services...")
    
    print(f"Successfully generated {len(services)} services!")
    return [s["id"] for s in services]


async def generate_bookings(conn, service_ids: list, num_bookings: int = 10000):
    """Generate sample bookings with realistic co-occurrence patterns."""
    print(f"Generating {num_bookings} bookings...")
    
    # Get all services with their categories
    result = await conn.fetch("SELECT id, category FROM services")
    service_categories = {row["id"]: row["category"] for row in result}
    
    # Create booking groups (services often booked together)
    booking_groups = []
    
    # Spa services often booked together
    spa_services = [sid for sid in service_ids if service_categories.get(sid) == "Spa & Wellness"]
    if len(spa_services) >= 2:
        for _ in range(min(30, len(spa_services) // 2)):
            group = random.sample(spa_services, random.randint(2, 3))
            booking_groups.append(group)
    
    # Dining + Entertainment
    dining_services = [sid for sid in service_ids if service_categories.get(sid) == "Dining"]
    entertainment_services = [sid for sid in service_ids if service_categories.get(sid) == "Entertainment"]
    if dining_services and entertainment_services:
        for _ in range(20):
            group = [random.choice(dining_services), random.choice(entertainment_services)]
            booking_groups.append(group)
    
    # Recreation packages
    recreation_services = [sid for sid in service_ids if service_categories.get(sid) == "Recreation"]
    if len(recreation_services) >= 2:
        for _ in range(min(25, len(recreation_services) // 2)):
            group = random.sample(recreation_services, random.randint(2, 3))
            booking_groups.append(group)
    
    # Room services often added together
    room_services = [sid for sid in service_ids if service_categories.get(sid) == "Room Services"]
    if len(room_services) >= 2:
        for _ in range(min(20, len(room_services) // 2)):
            group = random.sample(room_services, random.randint(2, 3))
            booking_groups.append(group)
    
    # Generate bookings
    bookings_inserted = 0
    base_date = datetime.now() - timedelta(days=90)
    
    for i in range(num_bookings):
        booking_id = f"BK-{uuid4().hex[:12].upper()}"
        guest_id = f"GUEST-{random.randint(1000, 9999)}"
        
        # Booking size (1-4 services)
        booking_size = random.choices([1, 2, 3, 4], weights=[0.3, 0.4, 0.2, 0.1])[0]
        
        # 60% chance to use realistic group, 40% random
        if random.random() < 0.6 and booking_groups and booking_size > 1:
            group = random.choice(booking_groups)
            if len(group) >= booking_size:
                booking_services = random.sample(group, booking_size)
            else:
                booking_services = group + random.sample(service_ids, booking_size - len(group))
        else:
            booking_services = random.sample(service_ids, min(booking_size, len(service_ids)))
        
        # Generate booking dates
        booking_date = base_date + timedelta(days=random.randint(0, 90))
        service_date = booking_date + timedelta(hours=random.randint(1, 48))
        
        # Insert booking items
        for service_id in booking_services:
            await conn.execute("""
                INSERT INTO bookings (booking_id, service_id, guest_id, booking_date, service_date)
                VALUES ($1, $2, $3, $4, $5)
            """, booking_id, str(service_id), guest_id, booking_date, service_date)
            bookings_inserted += 1
        
        if (i + 1) % 1000 == 0:
            print(f"Generated {i + 1} bookings ({bookings_inserted} booking items)...")
    
    print(f"Successfully generated {num_bookings} bookings with {bookings_inserted} booking items!")


async def main():
    """Main function to generate sample hospitality data."""
    import sys
    
    # Check if we should only generate bookings
    bookings_only = "--bookings-only" in sys.argv or "-b" in sys.argv
    
    print("Connecting to database...")
    conn = await asyncpg.connect(
        host=settings.POSTGRES_HOST,
        port=settings.POSTGRES_PORT,
        user=settings.POSTGRES_USER,
        password=settings.POSTGRES_PASSWORD,
        database=settings.POSTGRES_DB
    )
    
    try:
        if bookings_only:
            # Only generate bookings - fetch existing service IDs
            print("Fetching existing service IDs from database...")
            result = await conn.fetch("SELECT id FROM services")
            service_ids = [row["id"] for row in result]
            
            if not service_ids:
                print("ERROR: No services found in database!")
                print("Please run without --bookings-only to generate services first.")
                return
            
            print(f"Found {len(service_ids)} services in database.")
            await generate_bookings(conn, service_ids, num_bookings=10000)
            print("\nBooking data generation complete!")
        else:
            # Generate services and bookings
            service_ids = await generate_services(conn, num_services=500)
            await generate_bookings(conn, service_ids, num_bookings=10000)
            print("\nHospitality sample data generation complete!")
            print(f"Generated {len(service_ids)} services and 10,000 bookings")
        
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(main())

