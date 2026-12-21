"""
Kafka Producer Service
Publishes raw threat events to Kafka topics
"""

import json
import asyncio
from typing import Dict, Any, Optional
from kafka import KafkaProducer
from kafka.errors import KafkaError
import logging
import time

logger = logging.getLogger(__name__)


class KafkaProducerService:
    def __init__(self, bootstrap_servers: str):
        self.bootstrap_servers = bootstrap_servers
        self.producer: Optional[KafkaProducer] = None
        self._running = False
        self.messages_sent = 0
        self.messages_failed = 0

    def initialize(self):
        """Initialize the Kafka producer"""
        try:
            self.producer = KafkaProducer(
                bootstrap_servers=self.bootstrap_servers,
                value_serializer=lambda v: json.dumps(v).encode('utf-8'),
                key_serializer=lambda k: k.encode('utf-8') if k else None,
                acks='all',
                retries=3,
                max_in_flight_requests_per_connection=1,
                compression_type='gzip'
            )
            self._running = True
            logger.info(f"Kafka producer initialized: {self.bootstrap_servers}")
        except Exception as e:
            logger.error(f"Failed to initialize Kafka producer: {e}")
            raise

    def close(self):
        """Close the Kafka producer"""
        if self.producer:
            self._running = False
            self.producer.flush()
            self.producer.close()
            logger.info("Kafka producer closed")

    async def send_raw_threat(self, threat_data: Dict[str, Any]) -> bool:
        """
        Send raw threat event to the raw-threat-stream topic

        Args:
            threat_data: Raw threat event data

        Returns:
            True if sent successfully
        """
        if not self.producer:
            logger.error("Kafka producer not initialized")
            return False

        try:
            # Use source IP as partition key for ordering
            source_ip = threat_data.get("source_ip", "unknown")
            future = self.producer.send(
                topic="raw-threat-stream",
                key=source_ip,
                value=threat_data
            )

            # Wait for acknowledgment (with timeout)
            record_metadata = future.get(timeout=10)
            self.messages_sent += 1

            logger.debug(f"Message sent to {record_metadata.topic} "
                        f"[{record_metadata.partition}] at offset {record_metadata.offset}")
            return True

        except KafkaError as e:
            logger.error(f"Failed to send message to Kafka: {e}")
            self.messages_failed += 1
            return False
        except Exception as e:
            logger.error(f"Unexpected error sending to Kafka: {e}")
            self.messages_failed += 1
            return False

    async def send_classified_attack(self, attack_data: Dict[str, Any]) -> bool:
        """
        Send classified attack to the classified-attacks topic

        Args:
            attack_data: Classified attack event data

        Returns:
            True if sent successfully
        """
        if not self.producer:
            logger.error("Kafka producer not initialized")
            return False

        try:
            # Use attack type as partition key for specialized consumers
            attack_type = attack_data.get("attack_type", "unknown")
            future = self.producer.send(
                topic="classified-attacks",
                key=attack_type,
                value=attack_data
            )

            record_metadata = future.get(timeout=10)
            self.messages_sent += 1

            logger.debug(f"Classified attack sent to {record_metadata.topic}")
            return True

        except KafkaError as e:
            logger.error(f"Failed to send classified attack: {e}")
            self.messages_failed += 1
            return False
        except Exception as e:
            logger.error(f"Unexpected error: {e}")
            self.messages_failed += 1
            return False

    async def send_batch(self, messages: list, topic: str) -> int:
        """
        Send a batch of messages

        Args:
            messages: List of message dictionaries
            topic: Target topic

        Returns:
            Number of messages sent successfully
        """
        if not self.producer:
            return 0

        sent_count = 0
        for msg in messages:
            try:
                key = msg.get("source_ip") or msg.get("attack_type", "batch")
                self.producer.send(topic=topic, key=key, value=msg)
                sent_count += 1
            except Exception as e:
                logger.error(f"Failed to send batch message: {e}")

        # Flush to ensure all messages are sent
        self.producer.flush()
        self.messages_sent += sent_count

        return sent_count

    def get_stats(self) -> Dict[str, Any]:
        """Get producer statistics"""
        return {
            "messages_sent": self.messages_sent,
            "messages_failed": self.messages_failed,
            "running": self._running
        }


class MockKafkaProducer:
    """
    Mock Kafka producer for development/testing
    Stores messages in memory instead of sending to Kafka
    """

    def __init__(self):
        self.messages: Dict[str, list] = {
            "raw-threat-stream": [],
            "classified-attacks": []
        }
        self._running = True
        self.messages_sent = 0
        self.messages_failed = 0
        self._callbacks = []

    def add_callback(self, callback):
        """Add a callback for when messages are received"""
        self._callbacks.append(callback)

    async def send_raw_threat(self, threat_data: Dict[str, Any]) -> bool:
        """Store raw threat in memory"""
        self.messages["raw-threat-stream"].append(threat_data)
        self.messages_sent += 1

        # Trigger callbacks
        for callback in self._callbacks:
            await callback(threat_data)

        return True

    async def send_classified_attack(self, attack_data: Dict[str, Any]) -> bool:
        """Store classified attack in memory"""
        self.messages["classified-attacks"].append(attack_data)
        self.messages_sent += 1

        # Trigger callbacks
        for callback in self._callbacks:
            await callback(attack_data)

        return True

    def get_stats(self) -> Dict[str, Any]:
        """Get statistics"""
        return {
            "messages_sent": self.messages_sent,
            "messages_failed": self.messages_failed,
            "running": self._running,
            "queue_sizes": {k: len(v) for k, v in self.messages.items()}
        }
