"""
Background worker example for consuming Redis Streams.

This demonstrates how to build a robust stream consumer that processes
events from Redis Streams using consumer groups for fault tolerance.

Usage:
    # Run as a standalone worker
    python -m app.workers.stream_consumer --stream recommendation_events --group analytics_workers

    # Or integrate into your application
    from app.workers.stream_consumer import StreamConsumer
    consumer = StreamConsumer("recommendation_events", "analytics_workers", "worker-1")
    await consumer.start()
"""
import asyncio
import signal
import sys
from typing import Optional, Callable, Any
from uuid import uuid4
import json
from app.services.stream_service import stream_service
from app.redis_client import get_redis, close_redis


class StreamConsumer:
    """Consumer for processing Redis Stream events with automatic error handling."""
    
    def __init__(
        self,
        stream_name: str,
        group_name: str,
        consumer_name: Optional[str] = None,
        batch_size: int = 10,
        block_ms: int = 1000,
        on_message: Optional[Callable[[dict], Any]] = None
    ):
        """
        Initialize a stream consumer.
        
        Args:
            stream_name: Name of the stream to consume from
            group_name: Consumer group name
            consumer_name: Consumer identifier (auto-generated if None)
            batch_size: Number of messages to read per batch
            block_ms: Blocking time in milliseconds for XREADGROUP
            on_message: Callback function to process messages
        """
        self.stream_name = stream_name
        self.group_name = group_name
        self.consumer_name = consumer_name or f"consumer-{uuid4().hex[:8]}"
        self.batch_size = batch_size
        self.block_ms = block_ms
        self.on_message = on_message or self._default_handler
        self.running = False
        self._processing_count = 0
    
    async def _default_handler(self, message: dict) -> bool:
        """
        Default message handler - override with custom logic.
        
        Returns:
            True if message processed successfully, False otherwise
        """
        print(f"[{self.consumer_name}] Processing message {message.get('id')}: {message.get('event_type')}")
        return True
    
    async def _ensure_group_exists(self):
        """Ensure consumer group exists, create if it doesn't."""
        await stream_service.create_consumer_group(
            stream_name=self.stream_name,
            group_name=self.group_name,
            start_id="0"  # Read from beginning
        )
    
    async def _process_message(self, message: dict) -> bool:
        """
        Process a single message with error handling.
        
        Returns:
            True if successful, False otherwise
        """
        try:
            success = await self.on_message(message)
            if success:
                # Acknowledge successful processing
                await stream_service.acknowledge_event(
                    stream_name=self.stream_name,
                    group_name=self.group_name,
                    event_id=message["id"]
                )
                self._processing_count += 1
            return success
        except Exception as e:
            print(f"[{self.consumer_name}] Error processing message {message.get('id')}: {e}")
            # Message will remain in pending and can be retried
            return False
    
    async def _process_batch(self, messages: list):
        """Process a batch of messages."""
        for message in messages:
            await self._process_message(message)
    
    async def start(self):
        """Start consuming messages from the stream."""
        await self._ensure_group_exists()
        self.running = True
        
        print(f"[{self.consumer_name}] Starting consumer for stream '{self.stream_name}' in group '{self.group_name}'")
        
        while self.running:
            try:
                # Read messages from the consumer group
                messages = await stream_service.read_group(
                    stream_name=self.stream_name,
                    group_name=self.group_name,
                    consumer_name=self.consumer_name,
                    count=self.batch_size,
                    block_ms=self.block_ms
                )
                
                if messages:
                    await self._process_batch(messages)
                else:
                    # No messages available, check for pending messages
                    pending = await stream_service.read_pending(
                        stream_name=self.stream_name,
                        group_name=self.group_name,
                        consumer_name=self.consumer_name,
                        min_idle_time_ms=5000,  # Messages idle for 5+ seconds
                        count=self.batch_size
                    )
                    if pending:
                        await self._process_batch(pending)
                
            except Exception as e:
                print(f"[{self.consumer_name}] Error in consumer loop: {e}")
                await asyncio.sleep(1)  # Brief pause before retry
    
    async def stop(self):
        """Stop the consumer gracefully."""
        print(f"[{self.consumer_name}] Stopping consumer... (processed {self._processing_count} messages)")
        self.running = False
    
    def get_stats(self) -> dict:
        """Get consumer statistics."""
        return {
            "consumer_name": self.consumer_name,
            "stream": self.stream_name,
            "group": self.group_name,
            "messages_processed": self._processing_count,
            "running": self.running
        }


# Example handlers for different event types

async def recommendation_event_handler(message: dict) -> bool:
    """Example handler for recommendation events."""
    event_type = message.get("event_type")
    service_id = message.get("service_id")
    method = message.get("method")
    
    # Your custom processing logic here
    # e.g., update analytics, trigger alerts, etc.
    print(f"Processing recommendation: service={service_id}, method={method}")
    
    return True


async def booking_event_handler(message: dict) -> bool:
    """Example handler for booking events."""
    event_type = message.get("event_type")
    booking_id = message.get("booking_id")
    action = message.get("action")
    
    # Your custom processing logic here
    # e.g., send notifications, update inventory, etc.
    print(f"Processing booking: booking={booking_id}, action={action}")
    
    return True


async def availability_event_handler(message: dict) -> bool:
    """Example handler for availability events."""
    service_id = message.get("service_id")
    is_available = message.get("is_available") == "true"
    
    # Your custom processing logic here
    # e.g., update availability cache, trigger alerts, etc.
    print(f"Processing availability: service={service_id}, available={is_available}")
    
    return True


async def main():
    """Main entry point for running as a standalone worker."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Redis Stream Consumer Worker")
    parser.add_argument("--stream", required=True, help="Stream name to consume from")
    parser.add_argument("--group", required=True, help="Consumer group name")
    parser.add_argument("--consumer", help="Consumer name (auto-generated if not provided)")
    parser.add_argument("--batch-size", type=int, default=10, help="Batch size for processing")
    parser.add_argument("--block-ms", type=int, default=1000, help="Blocking time in milliseconds")
    
    args = parser.parse_args()
    
    # Select handler based on stream name
    handler_map = {
        "recommendation_events": recommendation_event_handler,
        "booking_events": booking_event_handler,
        "availability_events": availability_event_handler
    }
    
    handler = handler_map.get(args.stream, None)
    
    consumer = StreamConsumer(
        stream_name=args.stream,
        group_name=args.group,
        consumer_name=args.consumer,
        batch_size=args.batch_size,
        block_ms=args.block_ms,
        on_message=handler
    )
    
    # Setup signal handlers for graceful shutdown
    def signal_handler(sig, frame):
        print("\nReceived shutdown signal...")
        asyncio.create_task(consumer.stop())
    
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    try:
        await consumer.start()
    finally:
        await close_redis()


if __name__ == "__main__":
    asyncio.run(main())
