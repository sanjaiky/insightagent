"""Co-occurrence based recommendation service."""
from typing import List, Optional
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text
import redis.asyncio as redis
from app.config import settings
from app.models.recommendation import RecommendedService
from app.db.models import Service
from app.redis_client import get_redis
import json


class CoOccurrenceRecommender:
    """Co-occurrence recommender using booking history."""
    
    async def get_recommendations(
        self,
        db: AsyncSession,
        service_id: UUID,
        limit: int = 5
    ) -> List[RecommendedService]:
        """
        Get co-occurrence based recommendations for a hospitality service.
        
        Args:
            db: Database session
            service_id: ID of the service to get recommendations for
            limit: Maximum number of recommendations to return
            
        Returns:
            List of recommended services with co-occurrence scores
        """
        redis_client = await get_redis()
        cache_key = f"cooccurrence:{service_id}"
        
        # Try to get from Redis cache first
        cached_data = await redis_client.get(cache_key)
        if cached_data:
            recommendations_data = json.loads(cached_data)
            return [
                RecommendedService(**rec) for rec in recommendations_data
            ]
        
        # Compute co-occurrence scores from database
        recommendations = await self._compute_cooccurrence(db, service_id, limit)
        
        # Cache the results in Redis
        if recommendations:
            recommendations_data = [
                {
                    "id": str(rec.id),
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
            await redis_client.setex(
                cache_key,
                settings.CACHE_TTL_SECONDS,
                json.dumps(recommendations_data)
            )
        
        return recommendations
    
    async def _compute_cooccurrence(
        self,
        db: AsyncSession,
        service_id: UUID,
        limit: int
    ) -> List[RecommendedService]:
        """
        Compute co-occurrence scores from booking history.
        
        Uses Jaccard-like similarity: count(bookings with both) / sqrt(count(service_A) * count(service_B))
        """
        # Get all bookings that contain this service
        query = text("""
            WITH service_bookings AS (
                SELECT DISTINCT booking_id
                FROM bookings
                WHERE service_id = :service_id
            ),
            cooccurring_services AS (
                SELECT 
                    b.service_id,
                    COUNT(DISTINCT b.booking_id) as cooccurrence_count,
                    COUNT(DISTINCT sb.booking_id) as service_booking_count
                FROM bookings b
                INNER JOIN service_bookings sb ON b.booking_id = sb.booking_id
                WHERE b.service_id != :service_id
                GROUP BY b.service_id
            ),
            service_totals AS (
                SELECT 
                    service_id,
                    COUNT(DISTINCT booking_id) as total_bookings
                FROM bookings
                GROUP BY service_id
            )
            SELECT 
                cs.service_id,
                s.name,
                s.description,
                s.category,
                s.service_type,
                s.location,
                s.price,
                s.duration_minutes,
                s.availability_hours,
                CASE 
                    WHEN st.total_bookings > 0 AND cs.service_booking_count > 0
                    THEN cs.cooccurrence_count::float / SQRT(cs.service_booking_count::float * st.total_bookings::float)
                    ELSE 0
                END as score
            FROM cooccurring_services cs
            INNER JOIN service_totals st ON cs.service_id = st.service_id
            INNER JOIN services s ON cs.service_id = s.id
            ORDER BY score DESC
            LIMIT :limit
        """)
        
        result = await db.execute(
            query,
            {
                "service_id": str(service_id),
                "limit": limit
            }
        )
        
        recommendations = []
        for row in result.fetchall():
            recommendations.append(
                RecommendedService(
                    id=row.service_id,
                    name=row.name,
                    score=float(row.score),
                    category=row.category,
                    service_type=row.service_type,
                    description=row.description,
                    location=row.location,
                    price=float(row.price) if row.price else None,
                    duration_minutes=row.duration_minutes,
                    availability_hours=row.availability_hours
                )
            )
        
        return recommendations
    
    async def rebuild_cache(
        self,
        db: AsyncSession,
        service_id: Optional[UUID] = None
    ):
        """
        Rebuild co-occurrence cache for a specific service or all services.
        
        Args:
            db: Database session
            service_id: Optional service ID. If None, rebuilds for all services.
        """
        redis_client = await get_redis()
        
        if service_id:
            # Rebuild cache for a single service
            recommendations = await self._compute_cooccurrence(db, service_id, 100)
            cache_key = f"cooccurrence:{service_id}"
            
            if recommendations:
                recommendations_data = [
                    {
                        "id": str(rec.id),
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
                await redis_client.setex(
                    cache_key,
                    settings.CACHE_TTL_SECONDS,
                    json.dumps(recommendations_data)
                )
        else:
            # Rebuild cache for all services
            result = await db.execute(select(Service.id))
            service_ids = [row[0] for row in result.fetchall()]
            
            for sid in service_ids:
                await self.rebuild_cache(db, sid)


# Global instance
cooccurrence_recommender = CoOccurrenceRecommender()

