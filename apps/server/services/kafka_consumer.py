import json
import asyncio
from typing import Callable, Optional
from kafka import KafkaConsumer, TopicPartition
from kafka.errors import KafkaError
import logging

logger = logging.getLogger(__name__)


class KafkaConsumerService:
    def __init__(self, bootstrap_servers: str, topic: str, group_id: str):
        self.bootstrap_servers = bootstrap_servers
        self.topic = topic
        self.group_id = group_id
        self.consumer: Optional[KafkaConsumer] = None
        self._running = False
        self._callback: Optional[Callable] = None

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
                consumer_timeout_ms=1000
            )

            logger.info(f"Kafka consumer started on topic: {self.topic}")

            # Run consumer in a separate thread to not block the event loop
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, self._consume_messages)

        except Exception as e:
            logger.error(f"Failed to start Kafka consumer: {e}")
            raise

    def _consume_messages(self):
        """Consume messages (runs in executor)"""
        while self._running and self.consumer:
            try:
                messages = self.consumer.poll(timeout_ms=100)
                for topic_partition, messages in messages.items():
                    for message in messages:
                        asyncio.run_coroutine_threadsafe(
                            self._process_message(message.value),
                            asyncio.get_event_loop()
                        )
            except KafkaError as e:
                logger.error(f"Kafka error: {e}")
                break
            except Exception as e:
                logger.error(f"Unexpected error: {e}")
                break

    async def _process_message(self, message: dict):
        """Process a single Kafka message"""
        try:
            if self._callback:
                await self._callback(message)
        except Exception as e:
            logger.error(f"Error processing message: {e}")

    async def stop(self):
        """Stop the consumer"""
        self._running = False
        if self.consumer:
            self.consumer.close()
            logger.info("Kafka consumer stopped")

    async def send_message(self, topic: str, message: dict):
        """Send a message to Kafka (for testing)"""
        from kafka import KafkaProducer

        producer = KafkaProducer(
            bootstrap_servers=self.bootstrap_servers,
            value_serializer=lambda m: json.dumps(m).encode('utf-8')
        )

        try:
            producer.send(topic, value=message)
            producer.flush()
            logger.info(f"Message sent to {topic}")
        finally:
            producer.close()
