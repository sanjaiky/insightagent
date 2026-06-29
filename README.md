# Product Recommendation API

A production-ready product recommendation engine that provides top 5 similar products using two approaches:
1. **Content-Based Similarity** - Uses product embeddings (SentenceTransformer) with pgvector for vector similarity search
2. **Co-Occurrence** - Amazon-style "People Also Bought" recommendations based on order history

## Features

- 🎯 **Dual Recommendation Methods**: Content-based and co-occurrence approaches
- 🔄 **A/B Testing**: Automatic routing between methods with configurable split ratios
- 📊 **Real-time Event Streaming**: Redis Streams for event logging and analytics
- 🚀 **Vector Database**: PostgreSQL with pgvector extension for efficient similarity search
- 🐳 **Docker Support**: Complete Docker Compose setup for easy deployment
- 📈 **Performance**: Caching with Redis, optimized database queries

## Architecture

```
Client → FastAPI → A/B Testing Router → [Content-Based | Co-Occurrence] → PostgreSQL/pgvector + Redis
                                                      ↓
                                              Redis Streams (Events)
```

## Tech Stack

- **Python 3.11**
- **FastAPI** - Web framework
- **PostgreSQL + pgvector** - Vector database for embeddings
- **Redis** - Caching and event streaming
- **SentenceTransformer** - Embedding generation
- **Docker** - Containerization

## Quick Start

### Prerequisites

- Docker and Docker Compose
- (Optional) Python 3.11+ for local development

### Using Docker Compose

1. **Clone and navigate to the project:**
   ```bash
   cd recommendation-engine
   ```

2. **Start all services:**
   ```bash
   docker-compose up -d
   ```

3. **Initialize the database:**
   ```bash
   docker-compose exec api python -m app.db.init_db
   ```

4. **Generate sample data:**
   ```bash
   docker-compose exec api python scripts/generate_sample_data.py
   ```

5. **Access the API:**
   - API: http://localhost:8000
   - API Docs: http://localhost:8000/docs
   - Health Check: http://localhost:8000/health

### Local Development

1. **Set up virtual environment (recommended):**
   ```bash
   python3 -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

2. **Install dependencies:**
   ```bash
   pip install --upgrade pip
   pip install -r requirements.txt
   ```

2. **Set up environment variables:**
   ```bash
   cp .env.example .env
   # Edit .env with your database credentials
   ```

3. **Start PostgreSQL and Redis:**
   ```bash
   docker-compose up -d postgres redis
   ```

4. **Initialize database:**
   ```bash
   python -m app.db.init_db
   ```

5. **Generate sample data:**
   ```bash
   python scripts/generate_sample_data.py
   ```

6. **Run the API:**
   ```bash
   uvicorn app.main:app --reload
   ```

## API Endpoints

### Get Recommendations

```http
GET /recommendations/{product_id}?limit=5&method=content_based
```

**Parameters:**
- `product_id` (path) - UUID of the product
- `limit` (query, optional) - Number of recommendations (1-20, default: 5)
- `method` (query, optional) - Force method: `content_based` or `cooccurrence` (bypasses A/B testing)

**Response:**
```json
{
  "product_id": "uuid",
  "recommendations": [
    {
      "id": "uuid",
      "name": "Product Name",
      "score": 0.95,
      "category": "Electronics",
      "brand": "TechCorp",
      "price": 99.99
    }
  ],
  "method_used": "content_based",
  "total_recommendations": 5
}
```

### Health Check

```http
GET /health
```

### A/B Testing Configuration

**Get current config:**
```http
GET /admin/ab-config
```

**Update config:**
```http
POST /admin/ab-config
Content-Type: application/json

{
  "content_based_ratio": 0.6
}
```

### Get Product

```http
GET /products/{product_id}
```

## Configuration

Environment variables (see `.env.example`):

- `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`
- `REDIS_HOST`, `REDIS_PORT`, `REDIS_DB`
- `EMBEDDING_MODEL_NAME` - SentenceTransformer model (default: "all-MiniLM-L6-v2")
- `CACHE_TTL_SECONDS` - Redis cache TTL (default: 3600)

## Database Schema

### Products Table
- `id` (UUID) - Primary key
- `name`, `description`, `category`, `brand`, `price`
- `embedding` (VECTOR(384)) - Product embedding vector
- `created_at` (TIMESTAMP)

### Orders Table
- `id` (UUID) - Primary key
- `order_id` (VARCHAR) - Order identifier
- `product_id` (UUID) - Foreign key to products
- `created_at` (TIMESTAMP)

### Recommendation Events Table
- `id` (UUID) - Primary key
- `product_id` (UUID) - Product queried
- `method` (VARCHAR) - Method used
- `recommendations` (JSONB) - Recommended product IDs
- `response_time_ms` (INTEGER)
- `created_at` (TIMESTAMP)

## How It Works

### Content-Based Recommendations

1. Product metadata (name, description, category, brand, price range) is converted to embeddings using SentenceTransformer
2. Embeddings are stored in PostgreSQL using pgvector extension
3. Similarity search uses cosine distance: `1 - (embedding <=> query_embedding)`
4. IVFFlat index enables fast approximate nearest neighbor search

### Co-Occurrence Recommendations

1. Order history is analyzed to find products frequently bought together
2. Co-occurrence score: `count(orders with both) / sqrt(count(product_A) * count(product_B))`
3. Results are cached in Redis sorted sets for performance
4. Top N co-occurring products are returned

### A/B Testing

- Uses consistent hashing on product_id to ensure same product always gets same method
- Configurable split ratio (default: 50/50)
- Events logged to both PostgreSQL and Redis Streams for analysis

## Redis Streams

The system includes comprehensive Redis Streams support for real-time event logging, analytics, and distributed processing.

### Event Streams

Four main streams capture different event types:

1. **`recommendation_events`** - All recommendation requests
2. **`booking_events`** - Booking lifecycle events (created, updated, cancelled)
3. **`availability_events`** - Service availability checks
4. **`user_activity`** - General user activity (reserved for future use)

### Features

- ✅ **Automatic stream trimming** (10,000 message limit) to prevent memory bloat
- ✅ **Consumer groups** for distributed processing
- ✅ **At-least-once delivery** guarantees
- ✅ **Pending message recovery** for fault tolerance
- ✅ **Stream monitoring API** endpoints
- ✅ **Background worker** framework included

### Stream Management API

```http
# Get stream statistics
GET /streams/stats

# Read events from a stream
GET /streams/{stream_name}/events?count=100&latest=false

# Manage consumer groups
POST /streams/{stream_name}/groups/{group_name}
GET /streams/{stream_name}/groups

# Monitor pending messages
GET /streams/{stream_name}/groups/{group_name}/pending
```

### Background Workers

Run workers to process stream events:

```bash
python -m app.workers.stream_consumer \
    --stream recommendation_events \
    --group analytics_workers \
    --consumer worker-1
```

See [REDIS_STREAMING.md](REDIS_STREAMING.md) for complete documentation.

### Event Structure

Events in `recommendation_events` stream include fields:
- `product_id` - Product queried
- `method` - Method used
- `recommendations` - JSON array of recommended product IDs
- `timestamp` - Unix timestamp (milliseconds)
- `response_time_ms` - Response time in milliseconds

## Development

### Project Structure

```
recommendation-engine/
├── app/
│   ├── main.py              # FastAPI app
│   ├── config.py            # Configuration
│   ├── database.py          # PostgreSQL connection
│   ├── redis_client.py      # Redis connection
│   ├── models/              # Pydantic models
│   ├── services/            # Business logic
│   ├── api/                 # API routes
│   └── db/                  # Database initialization
├── scripts/                 # Utility scripts
├── tests/                   # Tests
├── docker-compose.yml       # Docker setup
├── Dockerfile              # API container
└── requirements.txt        # Dependencies
```

### Running Tests

```bash
pytest tests/
```

## Production Considerations

- Add authentication to `/admin/*` endpoints
- Configure CORS properly (currently allows all origins)
- Set up proper logging and monitoring
- Use connection pooling for database
- Configure Redis persistence
- Set up health checks and monitoring
- Consider using a dedicated vector database (Qdrant, Weaviate) for very large datasets

## License

MIT

