"""Redis Streams service for real-time event logging and processing."""
from typing import List, Dict, Any, Optional
from uuid import UUID
import json
import time
from datetime import datetime, timedelta
import redis.asyncio as redis
from app.redis_client import get_redis


class StreamService:
    """Enhanced service for logging events to Redis Streams with advanced features."""
    
    # Stream names for different event types
    STREAM_RECOMMENDATION_EVENTS = "recommendation_events"
    STREAM_BOOKING_EVENTS = "booking_events"
    STREAM_AVAILABILITY_EVENTS = "availability_events"
    STREAM_USER_ACTIVITY = "user_activity"
    
    # Default stream settings
    MAX_STREAM_LENGTH = 10000  # Maximum messages before trimming
    DEFAULT_TRIM_STRATEGY = "MAXLEN"  # or "MINID"
    
    async def log_recommendation_event(
        self,
        service_id: UUID,
        method: str,
        recommendations: List[Dict[str, Any]],
        response_time_ms: int,
        user_id: Optional[str] = None
    ) -> str:
        """
        Log a recommendation event to Redis Stream with automatic trimming.
        
        Args:
            service_id: Service ID that was queried
            method: Method used ('content_based' or 'cooccurrence')
            recommendations: List of recommended services (as dicts)
            response_time_ms: Response time in milliseconds
            user_id: Optional user/guest ID for tracking
            
        Returns:
            Stream entry ID
        """
        redis_client = await get_redis()
        
        # Prepare stream fields
        fields = {
            "service_id": str(service_id),
            "method": method,
            "recommendations": json.dumps(recommendations),
            "timestamp": str(int(time.time() * 1000)),
            "response_time_ms": str(response_time_ms),
            "event_type": "recommendation"
        }
        
        if user_id:
            fields["user_id"] = str(user_id)
        
        # Add to stream with automatic trimming to prevent memory bloat
        entry_id = await redis_client.xadd(
            self.STREAM_RECOMMENDATION_EVENTS,
            fields,
            maxlen=self.MAX_STREAM_LENGTH,
            approximate=True  # Approximate trimming is faster
        )
        
        return entry_id
    
    async def log_booking_event(
        self,
        booking_id: str,
        service_id: UUID,
        guest_id: str,
        action: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Log a booking event (create, update, cancel) to Redis Stream.
        
        Args:
            booking_id: Booking identifier
            service_id: Service ID
            guest_id: Guest identifier
            action: Action type ('created', 'updated', 'cancelled', 'confirmed')
            metadata: Optional additional metadata
            
        Returns:
            Stream entry ID
        """
        redis_client = await get_redis()
        
        fields = {
            "booking_id": str(booking_id),
            "service_id": str(service_id),
            "guest_id": str(guest_id),
            "action": action,
            "timestamp": str(int(time.time() * 1000)),
            "event_type": "booking"
        }
        
        if metadata:
            fields["metadata"] = json.dumps(metadata)
        
        entry_id = await redis_client.xadd(
            self.STREAM_BOOKING_EVENTS,
            fields,
            maxlen=self.MAX_STREAM_LENGTH,
            approximate=True
        )
        
        return entry_id
    
    async def log_availability_event(
        self,
        service_id: UUID,
        start_time: datetime,
        end_time: datetime,
        is_available: bool,
        number_of_guests: int,
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Log an availability check event to Redis Stream.
        
        Args:
            service_id: Service ID
            start_time: Requested start time
            end_time: Requested end time
            is_available: Whether service was available
            number_of_guests: Number of guests requested
            metadata: Optional additional metadata
            
        Returns:
            Stream entry ID
        """
        redis_client = await get_redis()
        
        fields = {
            "service_id": str(service_id),
            "start_time": start_time.isoformat(),
            "end_time": end_time.isoformat(),
            "is_available": str(is_available).lower(),
            "number_of_guests": str(number_of_guests),
            "timestamp": str(int(time.time() * 1000)),
            "event_type": "availability"
        }
        
        if metadata:
            fields["metadata"] = json.dumps(metadata)
        
        entry_id = await redis_client.xadd(
            self.STREAM_AVAILABILITY_EVENTS,
            fields,
            maxlen=self.MAX_STREAM_LENGTH,
            approximate=True
        )
        
        return entry_id
    
    async def log_event(
        self,
        stream_name: str,
        event_type: str,
        data: Dict[str, Any],
        maxlen: Optional[int] = None
    ) -> str:
        """
        Generic method to log any event to a stream.
        
        Args:
            stream_name: Name of the stream
            event_type: Type of event
            data: Event data dictionary
            maxlen: Maximum stream length (defaults to class default)
            
        Returns:
            Stream entry ID
        """
        redis_client = await get_redis()
        
        fields = {
            "event_type": event_type,
            "timestamp": str(int(time.time() * 1000)),
            **{k: json.dumps(v) if isinstance(v, (dict, list)) else str(v) for k, v in data.items()}
        }
        
        entry_id = await redis_client.xadd(
            stream_name,
            fields,
            maxlen=maxlen or self.MAX_STREAM_LENGTH,
            approximate=True
        )
        
        return entry_id
    
    async def read_events(
        self,
        stream_name: str,
        count: int = 100,
        start_id: str = "-",
        end_id: str = "+"
    ) -> List[Dict[str, Any]]:
        """
        Read events from a stream by ID range.
        
        Args:
            stream_name: Name of the stream
            count: Maximum number of events to read
            start_id: Start ID (use '-' for beginning, '0' for all, or specific ID)
            end_id: End ID (use '+' for end, or specific ID)
            
        Returns:
            List of events with parsed fields
        """
        redis_client = await get_redis()
        
        events = await redis_client.xrange(
            stream_name,
            min=start_id,
            max=end_id,
            count=count
        )
        
        return self._parse_stream_events(events)
    
    async def read_latest_events(
        self,
        stream_name: str,
        count: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Read the latest N events from a stream.
        
        Args:
            stream_name: Name of the stream
            count: Number of latest events to read
            
        Returns:
            List of latest events
        """
        redis_client = await get_redis()
        
        events = await redis_client.xrevrange(
            stream_name,
            max="+",
            min="-",
            count=count
        )
        
        # Reverse to get chronological order
        return list(reversed(self._parse_stream_events(events)))
    
    async def create_consumer_group(
        self,
        stream_name: str,
        group_name: str,
        start_id: str = "0",
        mkstream: bool = True
    ) -> bool:
        """
        Create a consumer group for processing events.
        
        Args:
            stream_name: Name of the stream
            group_name: Name of the consumer group
            start_id: Starting ID for the group ('0' for beginning, '$' for new messages only)
            mkstream: Create stream if it doesn't exist
            
        Returns:
            True if created, False if already exists
        """
        redis_client = await get_redis()
        
        try:
            await redis_client.xgroup_create(
                name=stream_name,
                groupname=group_name,
                id=start_id,
                mkstream=mkstream
            )
            return True
        except redis.ResponseError as e:
            error_str = str(e)
            # Group might already exist - that's okay
            if "BUSYGROUP" in error_str:
                return False
            raise
    
    async def delete_consumer_group(
        self,
        stream_name: str,
        group_name: str
    ):
        """Delete a consumer group."""
        redis_client = await get_redis()
        await redis_client.xgroup_destroy(stream_name, group_name)
    
    async def read_group(
        self,
        stream_name: str,
        group_name: str,
        consumer_name: str,
        count: int = 100,
        block_ms: int = 0
    ) -> List[Dict[str, Any]]:
        """
        Read events from a consumer group (blocking or non-blocking).
        
        Args:
            stream_name: Name of the stream
            group_name: Name of the consumer group
            consumer_name: Name of the consumer
            count: Maximum number of events to read
            block_ms: Block for this many milliseconds (0 for non-blocking)
            
        Returns:
            List of events with additional consumer metadata
        """
        redis_client = await get_redis()
        
        messages = await redis_client.xreadgroup(
            groupname=group_name,
            consumername=consumer_name,
            streams={stream_name: ">"},
            count=count,
            block=block_ms
        )
        
        result = []
        for stream, messages_list in messages:
            for message_id, fields in messages_list:
                event = self._parse_event_fields(fields)
                event["id"] = message_id.decode() if isinstance(message_id, bytes) else message_id
                event["_stream"] = stream.decode() if isinstance(stream, bytes) else stream
                result.append(event)
        
        return result
    
    async def read_pending(
        self,
        stream_name: str,
        group_name: str,
        consumer_name: Optional[str] = None,
        min_idle_time_ms: int = 0,
        count: int = 100
    ) -> List[Dict[str, Any]]:
        """
        Read pending messages for a consumer (or all consumers in group).
        
        Args:
            stream_name: Name of the stream
            group_name: Name of the consumer group
            consumer_name: Optional consumer name (None for all)
            min_idle_time_ms: Minimum idle time in milliseconds
            count: Maximum number of messages to return
            
        Returns:
            List of pending events with delivery info
        """
        redis_client = await get_redis()
        
        pending_list = await redis_client.xpending_range(
            name=stream_name,
            groupname=group_name,
            min="-",
            max="+",
            count=count,
            consumername=consumer_name
        )
        
        if not pending_list:
            return []
        
        # Filter by min_idle_time if specified
        if min_idle_time_ms > 0:
            current_time = int(time.time() * 1000)
            pending_list = [
                p for p in pending_list
                if (current_time - p.get('time_since_delivered', 0)) >= min_idle_time_ms
            ]
        
        # Read the actual messages
        result = []
        for pending_info in pending_list:
            message_id = pending_info['message_id']
            
            # Claim and read the message
            claimed = await redis_client.xclaim(
                name=stream_name,
                groupname=group_name,
                consumername=consumer_name or "reclaimer",
                min_idle_time=min_idle_time_ms,
                message_ids=[message_id]
            )
            
            if claimed:
                for msg_id, fields in claimed:
                    event = self._parse_event_fields(fields)
                    event["id"] = msg_id.decode() if isinstance(msg_id, bytes) else msg_id
                    event["_pending_info"] = pending_info
                    result.append(event)
        
        return result
    
    async def claim_pending(
        self,
        stream_name: str,
        group_name: str,
        consumer_name: str,
        min_idle_time_ms: int,
        message_ids: List[str]
    ) -> List[Dict[str, Any]]:
        """
        Claim pending messages for a consumer.
        
        Args:
            stream_name: Name of the stream
            group_name: Name of the consumer group
            consumer_name: Name of the consumer claiming messages
            min_idle_time_ms: Minimum idle time before claiming
            message_ids: List of message IDs to claim
            
        Returns:
            List of claimed events
        """
        redis_client = await get_redis()
        
        claimed = await redis_client.xclaim(
            name=stream_name,
            groupname=group_name,
            consumername=consumer_name,
            min_idle_time=min_idle_time_ms,
            message_ids=message_ids
        )
        
        result = []
        for msg_id, fields in claimed:
            event = self._parse_event_fields(fields)
            event["id"] = msg_id.decode() if isinstance(msg_id, bytes) else msg_id
            result.append(event)
        
        return result
    
    async def acknowledge_event(
        self,
        stream_name: str,
        group_name: str,
        event_id: str
    ) -> int:
        """
        Acknowledge processing of an event.
        
        Args:
            stream_name: Name of the stream
            group_name: Name of the consumer group
            event_id: ID of the event to acknowledge
            
        Returns:
            Number of messages acknowledged
        """
        redis_client = await get_redis()
        return await redis_client.xack(stream_name, group_name, event_id)
    
    async def acknowledge_events(
        self,
        stream_name: str,
        group_name: str,
        event_ids: List[str]
    ) -> int:
        """
        Acknowledge multiple events at once.
        
        Args:
            stream_name: Name of the stream
            group_name: Name of the consumer group
            event_ids: List of event IDs to acknowledge
            
        Returns:
            Number of messages acknowledged
        """
        redis_client = await get_redis()
        return await redis_client.xack(stream_name, group_name, *event_ids)
    
    async def get_stream_info(self, stream_name: str) -> Dict[str, Any]:
        """
        Get detailed information about a stream.
        
        Args:
            stream_name: Name of the stream
            
        Returns:
            Dictionary with stream information
        """
        redis_client = await get_redis()
        
        info = await redis_client.xinfo_stream(stream_name)
        
        # Convert bytes to strings if needed
        result = {}
        for key, value in info.items():
            if isinstance(key, bytes):
                key = key.decode()
            if isinstance(value, bytes):
                value = value.decode()
            result[key] = value
        
        return result
    
    async def get_consumer_groups(self, stream_name: str) -> List[Dict[str, Any]]:
        """
        Get all consumer groups for a stream.
        
        Args:
            stream_name: Name of the stream
            
        Returns:
            List of consumer group information
        """
        redis_client = await get_redis()
        
        groups = await redis_client.xinfo_groups(stream_name)
        
        result = []
        for group in groups:
            group_info = {}
            for key, value in group.items():
                if isinstance(key, bytes):
                    key = key.decode()
                if isinstance(value, bytes):
                    value = value.decode()
                group_info[key] = value
            result.append(group_info)
        
        return result
    
    async def get_consumers(
        self,
        stream_name: str,
        group_name: str
    ) -> List[Dict[str, Any]]:
        """
        Get all consumers in a consumer group.
        
        Args:
            stream_name: Name of the stream
            group_name: Name of the consumer group
            
        Returns:
            List of consumer information
        """
        redis_client = await get_redis()
        
        consumers = await redis_client.xinfo_consumers(stream_name, group_name)
        
        result = []
        for consumer in consumers:
            consumer_info = {}
            for key, value in consumer.items():
                if isinstance(key, bytes):
                    key = key.decode()
                if isinstance(value, bytes):
                    value = value.decode()
                consumer_info[key] = value
            result.append(consumer_info)
        
        return result
    
    async def trim_stream(
        self,
        stream_name: str,
        maxlen: int,
        approximate: bool = True
    ) -> int:
        """
        Trim a stream to a maximum length.
        
        Args:
            stream_name: Name of the stream
            maxlen: Maximum length after trimming
            approximate: Use approximate trimming (faster)
            
        Returns:
            Number of entries removed
        """
        redis_client = await get_redis()
        return await redis_client.xtrim(stream_name, maxlen=maxlen, approximate=approximate)
    
    async def delete_stream(self, stream_name: str) -> bool:
        """Delete a stream entirely."""
        redis_client = await get_redis()
        return bool(await redis_client.delete(stream_name))
    
    def _parse_stream_events(self, events: List) -> List[Dict[str, Any]]:
        """Helper to parse Redis stream events."""
        result = []
        for event_id, fields in events:
            event = self._parse_event_fields(fields)
            event["id"] = event_id.decode() if isinstance(event_id, bytes) else event_id
            result.append(event)
        return result
    
    def _parse_event_fields(self, fields: Dict) -> Dict[str, Any]:
        """Helper to parse and decode event fields."""
        event = {}
        for key, value in fields.items():
            key_str = key.decode() if isinstance(key, bytes) else key
            value_str = value.decode() if isinstance(value, bytes) else value
            
            # Try to parse JSON fields
            if key_str in ["recommendations", "metadata"]:
                try:
                    event[key_str] = json.loads(value_str)
                except (json.JSONDecodeError, TypeError):
                    event[key_str] = value_str
            else:
                event[key_str] = value_str
        
        return event


# Global instance
stream_service = StreamService()

