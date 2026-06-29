"""Embedding service using SentenceTransformer."""
from typing import List, Optional
from sentence_transformers import SentenceTransformer
from app.config import settings
import numpy as np


class EmbeddingService:
    """Service for generating and managing service embeddings."""
    
    _instance: Optional['EmbeddingService'] = None
    _model: Optional[SentenceTransformer] = None
    
    def __new__(cls):
        """Singleton pattern."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        """Initialize the embedding model."""
        if self._model is None:
            self._model = SentenceTransformer(settings.EMBEDDING_MODEL_NAME)
    
    def generate_embedding(self, text: str) -> List[float]:
        """
        Generate embedding for a given text.
        
        Args:
            text: Input text to embed
            
        Returns:
            List of floats representing the embedding vector
        """
        embedding = self._model.encode(text, normalize_embeddings=True)
        return embedding.tolist()
    
    def generate_service_embedding(
        self,
        name: str,
        description: Optional[str] = None,
        category: Optional[str] = None,
        service_type: Optional[str] = None,
        location: Optional[str] = None,
        price: Optional[float] = None,
        duration_minutes: Optional[int] = None,
        availability_hours: Optional[str] = None
    ) -> List[float]:
        """
        Generate embedding for a hospitality service from its metadata.
        
        Args:
            name: Service name
            description: Service description
            category: Service category (Spa & Wellness, Dining, etc.)
            service_type: Type of service (Amenity, Experience, Add-on)
            location: Location of service
            price: Service price
            duration_minutes: Duration in minutes
            availability_hours: Availability hours
            
        Returns:
            List of floats representing the service embedding vector
        """
        # Build text representation optimized for hospitality
        parts = [name]
        
        if description:
            parts.append(description)
        
        if category:
            parts.append(f"Category: {category}")
        
        if service_type:
            parts.append(f"Service type: {service_type}")
        
        if location:
            parts.append(f"Location: {location}")
        
        if price is not None:
            # Convert price to price range for better similarity
            if price == 0:
                price_range = "complimentary"
            elif price < 50:
                price_range = "budget"
            elif price < 150:
                price_range = "mid-range"
            else:
                price_range = "premium"
            parts.append(f"Price range: {price_range}")
        
        if duration_minutes:
            if duration_minutes < 30:
                duration_type = "quick service"
            elif duration_minutes < 120:
                duration_type = "standard service"
            else:
                duration_type = "extended experience"
            parts.append(f"Duration: {duration_type}")
        
        if availability_hours:
            parts.append(f"Available: {availability_hours}")
        
        text = " ".join(parts)
        return self.generate_embedding(text)
    
    def batch_generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        """
        Generate embeddings for multiple texts efficiently.
        
        Args:
            texts: List of input texts
            
        Returns:
            List of embedding vectors
        """
        embeddings = self._model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        return embeddings.tolist()


# Global instance
embedding_service = EmbeddingService()

