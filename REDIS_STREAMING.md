# Redis Streaming Documentation

This document describes the Redis Streams integration for real-time event logging and processing in the recommendation engine.

## Overview

Redis Streams provide a powerful, append-only log data structure that enables:
- **Real-time event streaming** for analytics and monitoring
- **Consumer groups** for distributed processing
- **At-least-once delivery** guarantees
- **Automatic message trimming** to prevent memory bloat
- **Fault tolerance** with pending message handling

## Architecture

### Streams

The system uses four main streams:

1. **`recommendation_events`** - Logs all recommendation requests
   - Fields: `service_id`, `method`, `recommendations`, `response_time_ms`, `timestamp`, `user_id` (optional)
   
2. **`booking_events`** - Logs all booking actions
   - Fields: `booking_id`, `service_id`, `guest_id`, `action`, `timestamp`, `metadata` (optional)
   - Actions: `created`, `updated`, `cancelled`, `confirmed`

3. **`availability_events`** - Logs availability checks
   - Fields: `service_id`, `start_time`, `end_time`, `is_available`, `number_of_guests`, `timestamp`

4. **`user_activity`** - General user activity stream (for future use)

### Automatic Trimming

All streams are automatically trimmed to a maximum length of 10,000 messages to prevent memory bloat. Trimming uses approximate mode for better performance.

## API Endpoints

### Stream Information

```http
GET /streams/info/{stream_name}
```

Get detailed information about a stream including length, first/last entries, etc.

### Read Events

```http
GET /streams/{stream_name}/events?count=100&start_id=-&end_id=+&latest=false
```

Read events from a stream:
- `count`: Number of events to read (1-1000)
- `start_id`: Start ID (`-` for beginning, `0` for all, or specific ID)
- `end_id`: End ID (`+` for end, or specific ID)
- `latest`: If `true`, get latest N events instead of range

### Consumer Groups

```http
POST /streams/{stream_name}/groups/{group_name}?start_id=0
GET /streams/{stream_name}/groups
DELETE /streams/{stream_name}/groups/{group_name}
```

Create, list, or delete consumer groups.

### Consumers

```http
GET /streams/{stream_name}/groups/{group_name}/consumers
```

Get all consumers in a consumer group.

### Pending Messages

```http
GET /streams/{stream_name}/groups/{group_name}/pending?consumer_name=&min_idle_ms=0&count=100
```

Get pending (unacknowledged) messages for a consumer group.

### Acknowledge Messages

```http
POST /streams/{stream_name}/groups/{group_name}/ack/{event_id}
```

Acknowledge that a message has been processed.

### Stream Statistics

```http
GET /streams/stats
```

Get statistics for all configured streams including length, first/last entries, and consumer group counts.

### Trim Stream

```http
POST /streams/{stream_name}/trim?maxlen=1000&approximate=true
```

Manually trim a stream to a maximum length.

## Usage Examples

### Logging Events

Events are automatically logged by the API endpoints. For manual logging:

```python
from app.services.stream_service import stream_service

# Log recommendation event
await stream_service.log_recommendation_event(
    service_id=service_id,
    method="content_based",
    recommendations=[...],
    response_time_ms=45,
    user_id="guest-123"  # optional
)

# Log booking event
await stream_service.log_booking_event(
    booking_id="BK-ABC123",
    service_id=service_id,
    guest_id="guest-123",
    action="created",
    metadata={"source": "web"}
)

# Log availability check
await stream_service.log_availability_event(
    service_id=service_id,
    start_time=datetime.now(),
    end_time=datetime.now() + timedelta(hours=1),
    is_available=True,
    number_of_guests=2
)
```

### Reading Events

```python
# Read latest 50 events
events = await stream_service.read_latest_events(
    "recommendation_events",
    count=50
)

# Read events in a range
events = await stream_service.read_events(
    "recommendation_events",
    count=100,
    start_id="1234567890-0",
    end_id="+"
)
```

### Consumer Groups

Consumer groups enable multiple workers to process the same stream while ensuring each message is processed by only one consumer.

```python
# Create a consumer group
await stream_service.create_consumer_group(
    stream_name="recommendation_events",
    group_name="analytics_workers",
    start_id="0"  # Read from beginning
)

# Read messages from the group
messages = await stream_service.read_group(
    stream_name="recommendation_events",
    group_name="analytics_workers",
    consumer_name="worker-1",
    count=10,
    block_ms=1000  # Block for 1 second if no messages
)

# Process and acknowledge
for message in messages:
    # ... process message ...
    await stream_service.acknowledge_event(
        stream_name="recommendation_events",
        group_name="analytics_workers",
        event_id=message["id"]
    )
```

## Background Workers

A production-ready worker example is provided at `app/workers/stream_consumer.py`.

### Running a Worker

```bash
# Run as standalone worker
python -m app.workers.stream_consumer \
    --stream recommendation_events \
    --group analytics_workers \
    --consumer worker-1 \
    --batch-size 10 \
    --block-ms 1000
```

### Custom Worker Implementation

```python
from app.workers.stream_consumer import StreamConsumer

async def my_handler(message: dict) -> bool:
    """Custom message handler."""
    # Process the message
    print(f"Processing: {message}")
    return True  # Return True to acknowledge

consumer = StreamConsumer(
    stream_name="recommendation_events",
    group_name="my_workers",
    consumer_name="worker-1",
    batch_size=10,
    block_ms=1000,
    on_message=my_handler
)

await consumer.start()
```

### Worker Features

- **Automatic consumer group creation**
- **Error handling** with retry logic
- **Pending message recovery** (handles messages from crashed workers)
- **Graceful shutdown** on SIGINT/SIGTERM
- **Statistics tracking**

## Advanced Features

### Pending Message Handling

When a consumer crashes, its messages remain in "pending" state. The worker automatically checks for pending messages:

```python
pending = await stream_service.read_pending(
    stream_name="recommendation_events",
    group_name="analytics_workers",
    consumer_name="worker-1",
    min_idle_time_ms=5000,  # Messages idle for 5+ seconds
    count=100
)
```

### Message Claiming

Manually claim pending messages from another consumer:

```python
claimed = await stream_service.claim_pending(
    stream_name="recommendation_events",
    group_name="analytics_workers",
    consumer_name="worker-2",
    min_idle_time_ms=60000,  # 1 minute
    message_ids=["1234567890-0"]
)
```

### Stream Information

Get detailed stream metrics:

```python
info = await stream_service.get_stream_info("recommendation_events")
# Returns: length, first-entry, last-entry, groups, etc.

groups = await stream_service.get_consumer_groups("recommendation_events")
consumers = await stream_service.get_consumers("recommendation_events", "analytics_workers")
```

### Stream Trimming

Manually trim streams to manage memory:

```python
removed = await stream_service.trim_stream(
    stream_name="recommendation_events",
    maxlen=5000,
    approximate=True  # Faster but less precise
)
```

## Best Practices

1. **Always acknowledge messages** after successful processing to prevent reprocessing
2. **Use consumer groups** for distributed processing
3. **Monitor pending messages** to detect stuck consumers
4. **Set appropriate trim limits** based on your retention needs
5. **Use batch processing** to improve throughput
6. **Handle errors gracefully** and log for monitoring

## Monitoring

Monitor your streams using the API:

```bash
# Get statistics for all streams
curl http://localhost:8000/streams/stats

# Check pending messages
curl "http://localhost:8000/streams/recommendation_events/groups/analytics_workers/pending"

# Get consumer information
curl http://localhost:8000/streams/recommendation_events/groups/analytics_workers/consumers
```

## Performance Considerations

- **Stream trimming**: Configured to automatically trim at 10,000 messages
- **Batch processing**: Read multiple messages at once for better throughput
- **Blocking reads**: Use blocking reads to avoid polling
- **Connection pooling**: Redis connection pool is configured for 50 max connections
- **Approximate trimming**: Faster but less precise (acceptable for high-volume streams)

## Error Handling

The stream service handles common errors:
- **Stream doesn't exist**: Automatically created with `mkstream=True`
- **Consumer group exists**: Silently ignored when creating groups
- **Pending messages**: Automatically recovered by workers
- **Network errors**: Retry logic in workers

## Integration with Analytics

Streams can be consumed by analytics services:

1. **Real-time dashboards**: Read latest events for live metrics
2. **Data pipelines**: Consumer groups can feed into data warehouses
3. **Alerting**: Monitor streams for anomalies
4. **Audit logs**: Complete event history for compliance

## Future Enhancements

Potential improvements:
- Stream replication for high availability
- Dead letter queues for failed messages
- Message filtering and routing
- Stream aggregation and windowing
- Integration with Apache Kafka for larger scale
