# Nginx Reverse Proxy Configuration

This directory contains the nginx configuration for the recommendation engine with reverse proxy, rate limiting, and load balancing features.

## Features

### 1. Reverse Proxy
- All requests to port 80 are proxied to the FastAPI backend service
- Proper proxy headers are set (X-Real-IP, X-Forwarded-For, etc.)
- Health check endpoint bypasses rate limiting

### 2. Rate Limiting
- **General rate limit**: 10 requests per second per IP (with burst of 20)
- **Strict rate limit**: 5 requests per second per IP for `/api/` endpoints (with burst of 10)
- Returns HTTP 429 (Too Many Requests) when limit is exceeded
- Custom JSON error response for rate limit violations

### 3. Load Balancing
- Uses `least_conn` algorithm (distributes to server with least connections)
- Automatic failover when backend servers are unhealthy
- Supports dynamic scaling with Docker Compose

## Usage

### Basic Setup

Start all services:
```bash
docker-compose up -d
```

The API will be accessible through nginx on port 80:
```bash
curl http://localhost/
curl http://localhost/health
curl http://localhost/api/recommendations/{product_id}
```

### Load Balancing with Multiple Instances

Scale the API service to multiple instances:
```bash
docker-compose up -d --scale api=3
```

This will start 3 API instances, and nginx will automatically distribute traffic across them using the least connections algorithm.

### Rate Limiting

Rate limits are applied per IP address:
- General endpoints: 10 requests/second (burst: 20)
- `/api/` endpoints: 5 requests/second (burst: 10)

When rate limit is exceeded, you'll receive:
```json
{
  "error": "Rate limit exceeded",
  "message": "Too many requests. Please try again later."
}
```

### Monitoring

View nginx logs:
```bash
docker-compose logs nginx
```

View access logs:
```bash
docker exec recommendation_nginx tail -f /var/log/nginx/access.log
```

View error logs:
```bash
docker exec recommendation_nginx tail -f /var/log/nginx/error.log
```

## Configuration

### Rate Limit Zones

The configuration defines three rate limit zones:
- `general_limit`: 10 requests/second
- `strict_limit`: 5 requests/second  
- `burst_limit`: 20 requests/second (currently unused, available for custom rules)

### Load Balancing Methods

Current method: `least_conn` (least connections)

To change the load balancing method, edit `nginx.conf` and modify the `upstream api_backend` block:

**Round-robin** (default if no method specified):
```nginx
upstream api_backend {
    server api:8000;
}
```

**IP Hash** (sticky sessions):
```nginx
upstream api_backend {
    ip_hash;
    server api:8000;
}
```

**Weighted**:
```nginx
upstream api_backend {
    server api:8000 weight=3;
    server api_2:8000 weight=1;
}
```

## Customization

### Adjusting Rate Limits

Edit `nginx/nginx.conf` and modify the `limit_req_zone` directives:

```nginx
# Change from 10r/s to 20r/s
limit_req_zone $binary_remote_addr zone=general_limit:10m rate=20r/s;
```

### Adding Custom Rate Limit Rules

Add new location blocks with specific rate limits:

```nginx
location /admin/ {
    limit_req zone=strict_limit burst=5 nodelay;
    proxy_pass http://api_backend;
}
```

## Troubleshooting

### Test nginx configuration
```bash
docker exec recommendation_nginx nginx -t
```

### Reload nginx configuration
```bash
docker exec recommendation_nginx nginx -s reload
```

### Check backend connectivity
```bash
docker exec recommendation_nginx wget -O- http://api:8000/health
```

