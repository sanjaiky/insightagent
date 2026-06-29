"""Personalized recommendation service combining multiple signals."""
from typing import List, Optional, Dict, Tuple
from uuid import UUID
from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_, desc
from sqlalchemy import text
import math

from app.db.models import (
    Service, Booking, GuestPreference, GuestActivity, 
    RecommendationConversion
)
from app.models.recommendation import RecommendedService
from app.services.content_recommender import content_recommender
from app.services.cooccurrence_recommender import cooccurrence_recommender


class PersonalizedRecommender:
    """Personalized recommender combining multiple signals for better guest experience."""
    
    def __init__(self):
        # Weights for different signals (tunable)
        self.weights = {
            "content_similarity": 0.25,
            "cooccurrence": 0.20,
            "guest_preferences": 0.25,
            "behavioral_signal": 0.15,
            "conversion_rate": 0.10,
            "loyalty_boost": 0.05
        }
    
    async def get_personalized_recommendations(
        self,
        db: AsyncSession,
        guest_id: str,
        service_id: Optional[UUID] = None,
        context: Optional[Dict] = None,
        limit: int = 10
    ) -> List[RecommendedService]:
        """
        Get personalized recommendations for a guest.
        
        Args:
            db: Database session
            guest_id: Guest identifier
            service_id: Optional service ID if viewing a specific service
            context: Optional context (time_of_day, occasion, stay_duration, etc.)
            limit: Maximum number of recommendations
            
        Returns:
            List of personalized recommended services with scores
        """
        # Get guest preferences and persona
        guest_pref = await self._get_guest_preferences(db, guest_id)
        guest_history = await self._get_guest_history(db, guest_id)
        
        # Determine which services to consider
        candidate_services = await self._get_candidate_services(
            db, guest_id, service_id, guest_history
        )
        
        if not candidate_services:
            # Fallback to content-based if no candidates
            if service_id:
                return await content_recommender.get_recommendations(
                    db, service_id, limit
                )
            return []
        
        # Score each candidate
        scored_services = []
        for service in candidate_services:
            score = await self._calculate_personalized_score(
                db, service, guest_id, guest_pref, guest_history, 
                service_id, context
            )
            scored_services.append((service, score))
        
        # Sort by score and return top recommendations
        scored_services.sort(key=lambda x: x[1], reverse=True)
        
        recommendations = []
        for service, score in scored_services[:limit]:
            recommendations.append(
                RecommendedService(
                    id=service.id,
                    name=service.name,
                    score=min(score, 1.0),  # Cap at 1.0
                    category=service.category,
                    service_type=service.service_type,
                    description=service.description,
                    location=service.location,
                    price=float(service.price) if service.price else None,
                    duration_minutes=service.duration_minutes,
                    availability_hours=service.availability_hours
                )
            )
        
        return recommendations
    
    async def _get_guest_preferences(
        self, 
        db: AsyncSession, 
        guest_id: str
    ) -> Optional[GuestPreference]:
        """Get guest preferences from database."""
        result = await db.execute(
            select(GuestPreference).where(GuestPreference.guest_id == guest_id)
        )
        return result.scalar_one_or_none()
    
    async def _get_guest_history(
        self,
        db: AsyncSession,
        guest_id: str
    ) -> Dict:
        """Get guest booking and activity history."""
        # Get bookings
        bookings_result = await db.execute(
            select(Booking, Service).join(Service).where(
                Booking.guest_id == guest_id,
                Booking.status != "cancelled"
            ).order_by(desc(Booking.created_at))
        )
        bookings = bookings_result.all()
        
        # Get recent activities (last 30 days)
        thirty_days_ago = datetime.utcnow() - timedelta(days=30)
        activities_result = await db.execute(
            select(GuestActivity).where(
                GuestActivity.guest_id == guest_id,
                GuestActivity.created_at >= thirty_days_ago
            ).order_by(desc(GuestActivity.created_at))
        )
        activities = activities_result.scalars().all()
        
        # Get viewed services
        viewed_services = [
            act.service_id for act in activities 
            if act.activity_type == "view" and act.service_id
        ]
        
        # Get booked service IDs (bookings is list of tuples: (Booking, Service))
        booked_services = [service.id for _, service in bookings]
        
        return {
            "booked_services": booked_services,
            "viewed_services": viewed_services,
            "total_bookings": len(bookings),
            "activities": activities
        }
    
    async def _get_candidate_services(
        self,
        db: AsyncSession,
        guest_id: str,
        service_id: Optional[UUID],
        guest_history: Dict
    ) -> List[Service]:
        """Get candidate services to score (exclude already booked)."""
        booked_services = guest_history.get("booked_services", [])
        
        query = select(Service)
        
        # Exclude already booked services
        if booked_services:
            query = query.where(~Service.id.in_(booked_services))
        
        # If service_id provided, start with similar services
        if service_id:
            # Get content-based recommendations first
            try:
                content_recs = await content_recommender.get_recommendations(
                    db, service_id, limit=20
                )
                candidate_ids = [rec.id for rec in content_recs]
                
                if candidate_ids:
                    query = query.where(Service.id.in_(candidate_ids))
                else:
                    # Fallback to all services
                    pass
            except:
                pass
        
        # Limit to reasonable number for scoring
        query = query.limit(50)
        
        result = await db.execute(query)
        return list(result.scalars().all())
    
    async def _calculate_personalized_score(
        self,
        db: AsyncSession,
        service: Service,
        guest_id: str,
        guest_pref: Optional[GuestPreference],
        guest_history: Dict,
        source_service_id: Optional[UUID],
        context: Optional[Dict]
    ) -> float:
        """Calculate personalized score for a service."""
        score = 0.0
        
        # 1. Content similarity (if source service provided)
        if source_service_id:
            try:
                content_recs = await content_recommender.get_recommendations(
                    db, source_service_id, limit=50
                )
                for rec in content_recs:
                    if rec.id == service.id:
                        score += rec.score * self.weights["content_similarity"]
                        break
            except:
                pass
        
        # 2. Co-occurrence signal
        if source_service_id:
            try:
                cooc_recs = await cooccurrence_recommender.get_recommendations(
                    db, source_service_id, limit=50
                )
                for rec in cooc_recs:
                    if rec.id == service.id:
                        score += rec.score * self.weights["cooccurrence"]
                        break
            except:
                pass
        
        # 3. Guest preferences match
        if guest_pref:
            pref_score = self._match_preferences(service, guest_pref)
            score += pref_score * self.weights["guest_preferences"]
        
        # 4. Behavioral signals (views, searches)
        behavior_score = self._calculate_behavioral_score(
            service, guest_history, context
        )
        score += behavior_score * self.weights["behavioral_signal"]
        
        # 5. Conversion rate (how often this service converts from recommendations)
        conversion_rate = await self._get_service_conversion_rate(db, service.id)
        score += conversion_rate * self.weights["conversion_rate"]
        
        # 6. Loyalty boost (VIP guests get higher scores)
        if guest_pref and guest_pref.loyalty_tier:
            loyalty_boost = self._get_loyalty_boost(guest_pref.loyalty_tier)
            score += loyalty_boost * self.weights["loyalty_boost"]
        
        # 7. Price range match
        if guest_pref and guest_pref.preferred_price_range and service.price:
            price_match = self._match_price_range(
                float(service.price), guest_pref.preferred_price_range
            )
            score += price_match * 0.05  # Small boost for price match
        
        # 8. Context-based boosts
        if context:
            context_boost = self._calculate_context_boost(service, context)
            score += context_boost * 0.05
        
        return score
    
    def _match_preferences(
        self, 
        service: Service, 
        guest_pref: GuestPreference
    ) -> float:
        """Calculate how well service matches guest preferences."""
        score = 0.0
        
        # Category match
        if guest_pref.preferred_categories:
            if service.category in guest_pref.preferred_categories:
                score += 0.5
        
        # Preferences JSON match (flexible matching)
        if guest_pref.preferences:
            pref_dict = guest_pref.preferences if isinstance(guest_pref.preferences, dict) else {}
            
            # Match service attributes to preferences
            if service.service_type and pref_dict.get("preferred_service_types"):
                if service.service_type in pref_dict["preferred_service_types"]:
                    score += 0.3
            
            if service.location and pref_dict.get("preferred_locations"):
                if service.location in pref_dict["preferred_locations"]:
                    score += 0.2
        
        return min(score, 1.0)
    
    def _calculate_behavioral_score(
        self,
        service: Service,
        guest_history: Dict,
        context: Optional[Dict]
    ) -> float:
        """Calculate score based on guest behavior."""
        score = 0.0
        
        viewed_services = guest_history.get("viewed_services", [])
        
        # Boost if service was viewed recently
        if service.id in viewed_services:
            score += 0.6
        
        # Boost if service category matches frequently viewed categories
        activities = guest_history.get("activities", [])
        viewed_categories = {}
        for act in activities:
            if act.activity_type == "view" and act.service_id:
                # We'd need to join with Service, but for simplicity, we'll use a different approach
                pass
        
        return min(score, 1.0)
    
    async def _get_service_conversion_rate(
        self,
        db: AsyncSession,
        service_id: UUID
    ) -> float:
        """Get conversion rate for a service (how often it converts from recommendations)."""
        # Get total times service was recommended
        total_shown = await db.execute(
            select(func.count(RecommendationConversion.id)).where(
                RecommendationConversion.recommended_service_id == service_id
            )
        )
        total = total_shown.scalar() or 0
        
        if total == 0:
            return 0.5  # Default neutral score
        
        # Get times it was booked
        total_booked = await db.execute(
            select(func.count(RecommendationConversion.id)).where(
                RecommendationConversion.recommended_service_id == service_id,
                RecommendationConversion.booked_at.isnot(None)
            )
        )
        booked = total_booked.scalar() or 0
        
        return booked / total
    
    def _get_loyalty_boost(self, loyalty_tier: str) -> float:
        """Get boost factor based on loyalty tier."""
        boosts = {
            "new": 0.0,
            "regular": 0.2,
            "vip": 0.5,
            "platinum": 0.8
        }
        return boosts.get(loyalty_tier.lower(), 0.0)
    
    def _match_price_range(self, price: float, preferred_range: str) -> float:
        """Match service price to guest's preferred price range."""
        ranges = {
            "budget": (0, 50),
            "mid-range": (50, 150),
            "premium": (150, float('inf')),
            "complimentary": (0, 0)
        }
        
        if preferred_range not in ranges:
            return 0.0
        
        min_price, max_price = ranges[preferred_range]
        
        if preferred_range == "complimentary" and price == 0:
            return 1.0
        elif preferred_range != "complimentary" and min_price <= price <= max_price:
            return 1.0
        
        return 0.0
    
    def _calculate_context_boost(
        self,
        service: Service,
        context: Dict
    ) -> float:
        """Calculate boost based on current context."""
        boost = 0.0
        
        # Time of day matching
        if "time_of_day" in context:
            time_of_day = context["time_of_day"]
            # Boost breakfast/brunch services in morning
            if time_of_day == "morning" and service.category == "Dining":
                if "breakfast" in service.name.lower() or "brunch" in service.name.lower():
                    boost += 0.3
            
            # Boost spa services in afternoon
            if time_of_day == "afternoon" and service.category == "Spa & Wellness":
                boost += 0.2
            
            # Boost dinner services in evening
            if time_of_day == "evening" and service.category == "Dining":
                if "dinner" in service.name.lower():
                    boost += 0.3
        
        # Special occasion matching
        if "occasion" in context:
            occasion = context["occasion"]
            if occasion == "anniversary" and "romantic" in service.description.lower():
                boost += 0.4
            if occasion == "birthday" and "celebration" in service.description.lower():
                boost += 0.4
        
        return min(boost, 1.0)
    
    async def get_bundle_recommendations(
        self,
        db: AsyncSession,
        guest_id: str,
        base_service_id: UUID,
        limit: int = 5
    ) -> List[Tuple[RecommendedService, float]]:
        """
        Get bundle recommendations (services that work well together).
        
        Returns list of (service, bundle_discount_percentage) tuples.
        """
        # Get personalized recommendations
        recommendations = await self.get_personalized_recommendations(
            db, guest_id, base_service_id, limit=limit * 2
        )
        
        # Filter and add bundle logic
        bundles = []
        base_service_result = await db.execute(
            select(Service).where(Service.id == base_service_id)
        )
        base_service = base_service_result.scalar_one_or_none()
        
        if not base_service:
            return []
        
        # Services that complement the base service
        for rec in recommendations:
            # Calculate bundle discount (higher value bundles get better discounts)
            base_price = float(base_service.price) if base_service.price else 0
            rec_price = rec.price or 0
            total_price = base_price + rec_price
            
            # Bundle discount based on total value
            if total_price > 200:
                discount = 0.15  # 15% off
            elif total_price > 100:
                discount = 0.10  # 10% off
            else:
                discount = 0.05  # 5% off
            
            bundles.append((rec, discount))
        
        return bundles[:limit]


# Global instance
personalized_recommender = PersonalizedRecommender()
