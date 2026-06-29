"""Content-based recommendation service using pgvector."""
from typing import List, Optional
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text
from app.services.embedding_service import embedding_service
from app.models.recommendation import RecommendedService
from app.db.models import Service


class ContentBasedRecommender:
    """Content-based recommender using vector similarity."""
    
    async def get_recommendations(
        self,
        db: AsyncSession,
        service_id: UUID,
        limit: int = 5
    ) -> List[RecommendedService]:
        """
        Get content-based recommendations for a hospitality service.
        
        Args:
            db: Database session
            service_id: ID of the service to get recommendations for
            limit: Maximum number of recommendations to return
            
        Returns:
            List of recommended services with similarity scores
        """
        # First, get the service and its embedding
        result = await db.execute(select(Service).where(Service.id == service_id))
        service = result.scalar_one_or_none()
        
        if not service:
            raise ValueError(f"Service with id {service_id} not found")
        
        # If service doesn't have an embedding, generate one
        if service.embedding is None:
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
            
            # Store the embedding in the database
            # pgvector Vector type accepts list/numpy array
            service.embedding = embedding
            await db.commit()
            await db.refresh(service)
        
        # Get embedding as list
        if hasattr(service.embedding, 'tolist'):
            embedding = service.embedding.tolist()
        elif hasattr(service.embedding, '__iter__'):
            embedding = list(service.embedding)
        else:
            embedding = service.embedding
        
        # Format embedding as PostgreSQL vector: [1,2,3]
        embedding_str = "[" + ",".join(map(str, embedding)) + "]"
        
        # Find similar services using cosine distance
        # pgvector uses <=> for cosine distance (0 = identical, 1 = orthogonal)
        # We convert to similarity: 1 - distance
        # Note: We still use raw SQL for pgvector operators as they're not directly supported in ORM
        similarity_query = text("""
            SELECT 
                id,
                name,
                description,
                category,
                service_type,
                location,
                price,
                duration_minutes,
                availability_hours,
                1 - (embedding <=> CAST(:query_embedding AS vector)) as similarity
            FROM services
            WHERE id != :service_id
                AND embedding IS NOT NULL
            ORDER BY embedding <=> CAST(:query_embedding AS vector)
            LIMIT :limit
        """)
        
        result = await db.execute(
            similarity_query,
            {
                "service_id": str(service_id),
                "query_embedding": embedding_str,
                "limit": limit
            }
        )
        
        recommendations = []
        for row in result.fetchall():
            recommendations.append(
                RecommendedService(
                    id=row.id,
                    name=row.name,
                    score=float(row.similarity),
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
    
    async def ensure_service_has_embedding(
        self,
        db: AsyncSession,
        service_id: UUID
    ) -> bool:
        """
        Ensure a service has an embedding, generating one if needed.
        
        Args:
            db: Database session
            service_id: ID of the service
            
        Returns:
            True if embedding was created/updated, False if it already existed
        """
        # Check if service has embedding
        result = await db.execute(select(Service).where(Service.id == service_id))
        service = result.scalar_one_or_none()
        
        if not service:
            raise ValueError(f"Service with id {service_id} not found")
        
        if service.embedding is not None:
            return False
        
        # Generate and store embedding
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
        
        # Store embedding using ORM
        service.embedding = embedding
        await db.commit()
        
        return True


# Global instance
content_recommender = ContentBasedRecommender()

