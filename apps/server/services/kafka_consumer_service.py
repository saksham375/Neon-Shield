"""
Kafka Consumer Service
Consumes raw threat events and processes them through the ML pipeline
"""

import json
import asyncio
from typing import Dict, Any, Callable, Optional
from kafka import KafkaConsumer, TopicPartition
from kafka.errors import KafkaError
import logging
import time
import threading

logger = logging.getLogger(__name__)


class KafkaConsumerService:
    def __init__(self, bootstrap_servers: str, topic: str, group_id: str):
        self.bootstrap_servers = bootstrap_servers
        self.topic = topic
        self.group_id = group_id
        self.consumer: Optional[KafkaConsumer] = None
        self._running = False
        self._callback: Optional[Callable] = None
        self._thread: Optional[threading.Thread] = None
        self.messages_consumed = 0

    async def start(self, callback: Callable):
        """Start consuming messages from Kafka"""
        self._callback = callback
        self._running = True

        try:
            self.consumer = KafkaConsumer(
                self.topic,
                bootstrap_servers=self.bootstrap_servers,
                group_id=self.group_id,
                auto_offset_reset='latest',
                enable_auto_commit=True,
                value_deserializer=lambda m: json.loads(m.decode('utf-8')),
                consumer_timeout_ms=1000,
                max_poll_records=100
            )

            logger.info(f"Kafka consumer started on topic: {self.topic}")

            # Run consumer in a separate thread
            self._thread = threading.Thread(target=self._consume_loop, daemon=True)
            self._thread.start()

        except Exception as e:
            logger.error(f"Failed to start Kafka consumer: {e}")
            raise

    def _consume_loop(self):
        """Consume messages in a loop (runs in thread)"""
        while self._running and self.consumer:
            try:
                messages = self.consumer.poll(timeout_ms=100)
                for topic_partition, msgs in messages.items():
                    for message in msgs:
                        try:
                            # Process message synchronously in thread
                            asyncio.run(self._process_message(message.value))
                            self.messages_consumed += 1
                        except Exception as e:
                            logger.error(f"Error processing message: {e}")
            except KafkaError as e:
                logger.error(f"Kafka error: {e}")
                time.sleep(1)
            except Exception as e:
                logger.error(f"Unexpected error: {e}")
                time.sleep(1)

    async def _process_message(self, message: dict):
        """Process a single Kafka message"""
        if self._callback:
            await self._callback(message)

    async def stop(self):
        """Stop the consumer"""
        self._running = False
        if self._thread:
            self._thread.join(timeout=5)
        if self.consumer:
            self.consumer.close()
            logger.info("Kafka consumer stopped")

    def get_stats(self) -> Dict[str, Any]:
        """Get consumer statistics"""
        return {
            "messages_consumed": self.messages_consumed,
            "running": self._running,
            "topic": self.topic,
            "group_id": self.group_id
        }


class MockKafkaConsumer:
    """
    Mock Kafka consumer for development/testing
    Reads from in-memory queue instead of Kafka
    """

    def __init__(self, topic: str, group_id: str):
        self.topic = topic
        self.group_id = group_id
        self._running = False
        self._callback: Optional[Callable] = None
        self._queue: asyncio.Queue = asyncio.Queue()
        self.messages_consumed = 0
        self._task: Optional[asyncio.Task] = None

    async def start(self, callback: Callable):
        """Start consuming messages from queue"""
        self._callback = callback
        self._running = True
        logger.info(f"Mock Kafka consumer started for topic: {self.topic}")

    async def inject_message(self, message: dict):
        """Inject a message into the queue (for testing)"""
        await self._queue.put(message)

    async def process_queue(self):
        """Process messages from the queue"""
        while self._running:
            try:
                message = await asyncio.wait_for(self._queue.get(), timeout=1.0)
                if self._callback:
                    await self._callback(message)
                self.messages_consumed += 1
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                logger.error(f"Error processing queue message: {e}")

    async def stop(self):
        """Stop the consumer"""
        self._running = False
        if self._task:
            self._task.cancel()
        logger.info("Mock Kafka consumer stopped")

    def get_stats(self) -> Dict[str, Any]:
        """Get consumer statistics"""
        return {
            "messages_consumed": self.messages_consumed,
            "running": self._running,
            "topic": self.topic,
            "queue_size": self._queue.qsize()
        }
