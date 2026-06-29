"""FastAPI application entry point."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from app.api.routes import router
from app.redis_client import get_redis, close_redis
from app.config import settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager for startup and shutdown events."""
    # Startup
    print("Starting up...")
    
    # Initialize Redis connection
    await get_redis()
    print("Redis connection initialized")
    
    # Initialize embedding service (loads model)
    from app.services.embedding_service import embedding_service
    print(f"Embedding model '{settings.EMBEDDING_MODEL_NAME}' loaded")
    
    yield
    
    # Shutdown
    print("Shutting down...")
    await close_redis()
    print("Redis connection closed")


# Create FastAPI app
app = FastAPI(
    title="Service Recommendation API",
    description="API for service recommendations using content-based similarity and co-occurrence",
    version="1.0.0",
    lifespan=lifespan
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify allowed origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(router, tags=["recommendations"])


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "message": "Service Recommendation API",
        "version": "1.0.0",
        "docs": "/docs"
    }

