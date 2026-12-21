"""
Proxy Labeling Service
Auto-labels attack events using AbuseIPDB + Cloudflare correlation
"""

import asyncio
import hashlib
import uuid
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
import logging
import json

logger = logging.getLogger(__name__)


class ProxyLabeler:
    """
    Confidence-Based Auto-Labeler for training data

    Flow:
    1. Monitor traffic spikes from Cloudflare
    2. Correlate with AbuseIPDB confidence scores
    3. Auto-label as 'attack' if both sources agree
    4. Store labeled samples for retraining
    """

    def __init__(
        self,
        abuseipdb_connector,
        redis_cache,
        timescale_db,
        confidence_threshold: int = 95,
        reports_threshold: int = 50,
        labeling_interval: int = 300  # 5 minutes
    ):
        self.abuseipdb = abuseipdb_connector
        self.redis = redis_cache
        self.db = timescale_db
        self.confidence_threshold = confidence_threshold
        self.reports_threshold = reports_threshold
        self.labeling_interval = labeling_interval
        self._running = False
        self._task: Optional[asyncio.Task] = None
        self.labeled_count = 0

    async def start(self):
        """Start the proxy labeling loop"""
        self._running = True
        logger.info(f"Proxy labeler started (interval: {self.labeling_interval}s)")

        while self._running:
            try:
                await self._labeling_cycle()
                await asyncio.sleep(self.labeling_interval)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Labeling cycle error: {e}")
                await asyncio.sleep(self.labeling_interval)

    async def stop(self):
        """Stop the proxy labeler"""
        self._running = False
        if self._task:
            self._task.cancel()
        logger.info("Proxy labeler stopped")

    async def _labeling_cycle(self):
        """Execute one labeling cycle"""
        logger.debug("Running labeling cycle...")

        # Get recent attacks from Redis
        recent_attacks = await self.redis.get_recent_attacks(count=100)

        if not recent_attacks:
            return

        # Extract unique source IPs
        source_ips = list(set(
            attack.get("source_ip")
            for attack in recent_attacks
            if attack.get("source_ip")
        ))

        if not source_ips:
            return

        # Check AbuseIPDB for each IP (batch if possible)
        labeled_events = []

        for ip in source_ips[:50]:  # Limit to 50 IPs per cycle
            try:
                reputation = await self._check_reputation(ip)
                if reputation:
                    # Find matching attacks from this IP
                    matching_attacks = [
                        a for a in recent_attacks
                        if a.get("source_ip") == ip
                    ]

                    for attack in matching_attacks:
                        labeled = self._create_labeled_event(attack, reputation)
                        if labeled:
                            labeled_events.append(labeled)
            except Exception as e:
                logger.debug(f"Failed to check IP {ip}: {e}")

        # Store labeled events
        if labeled_events:
            await self._store_labeled_events(labeled_events)
            self.labeled_count += len(labeled_events)
            logger.info(f"Labeled {len(labeled_events)} events (total: {self.labeled_count})")

    async def _check_reputation(self, ip_address: str) -> Optional[Dict[str, Any]]:
        """Check IP reputation with AbuseIPDB"""
        # Check Redis cache first
        cached = await self.redis.get_reputation(ip_address)
        if cached:
            return cached

        # Query AbuseIPDB
        if self.abuseipdb and self.abuseipdb.can_make_request():
            reputation = await self.abuseipdb.check_ip(ip_address)
            if reputation:
                # Cache in Redis
                await self.redis.cache_reputation(ip_address, reputation)
                return reputation

        return None

    def _create_labeled_event(
        self,
        attack: Dict[str, Any],
        reputation: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """
        Create a labeled training event if confidence thresholds are met

        Returns None if not confident enough to label
        """
        confidence_score = reputation.get("confidence_score", 0)
        total_reports = reputation.get("total_reports", 0)

        # Check thresholds
        if confidence_score < self.confidence_threshold:
            return None
        if total_reports < self.reports_threshold:
            return None

        # Extract features from attack
        features = {
            "packet_rate": attack.get("volume_rps", attack.get("volume", 100)),
            "avg_packet_size": attack.get("packet_size", 512),
            "syn_ack_ratio": attack.get("syn_ack_ratio", 0.5),
            "unique_ports": attack.get("unique_ports", 5),
            "protocol_tcp": 1 if attack.get("protocol") == "TCP" else 0,
            "protocol_udp": 1 if attack.get("protocol") == "UDP" else 0,
            "ip_reputation_score": confidence_score / 100,
            "request_frequency": attack.get("volume_rps", 100),
            "user_agent_entropy": attack.get("user_agent_entropy", 2.0)
        }

        # Map attack type to our labels
        attack_type = attack.get("attack_type", "unknown")
        label_map = {
            "udp_flood": 0,
            "syn_flood": 1,
            "http_flood": 2,
            "unknown": 3
        }
        label = label_map.get(attack_type, 3)

        # Create labeled event
        source_ip = attack.get("source_ip", "0.0.0.0")
        source_ip_hash = hashlib.sha256(source_ip.encode()).hexdigest()[:16]

        return {
            "id": str(uuid.uuid4()),
            "timestamp": attack.get("timestamp", datetime.utcnow().isoformat()),
            "source_ip_hash": source_ip_hash,
            "features": features,
            "label": attack_type,
            "label_numeric": label,
            "label_source": "abuseipdb_proxy",
            "confidence": confidence_score / 100,
            "total_reports": total_reports,
            "original_attack": attack.get("id")
        }

    async def _store_labeled_events(self, events: List[Dict[str, Any]]):
        """Store labeled events in TimescaleDB"""
        if not self.db:
            return

        try:
            # Store in labeled_training_data table
            for event in events:
                await self.db.store_attack({
                    "id": event["id"],
                    "timestamp": event["timestamp"],
                    "source_ip_hash": event["source_ip_hash"],
                    "attack_type": event["label"],
                    "confidence": event["confidence"],
                    "metadata": {
                        "features": event["features"],
                        "label_source": event["label_source"],
                        "total_reports": event["total_reports"]
                    }
                })
        except Exception as e:
            logger.error(f"Failed to store labeled events: {e}")

    def get_stats(self) -> Dict[str, Any]:
        """Get proxy labeling statistics"""
        return {
            "running": self._running,
            "labeled_count": self.labeled_count,
            "confidence_threshold": self.confidence_threshold,
            "reports_threshold": self.reports_threshold,
            "labeling_interval": self.labeling_interval
        }


class MockProxyLabeler:
    """Mock proxy labeler for development/testing"""

    def __init__(self):
        self._running = False
        self.labeled_count = 0
        self.labeled_events: List[Dict] = []

    async def start(self):
        self._running = True
        logger.info("Mock proxy labeler started")

    async def stop(self):
        self._running = False

    async def label_event(self, event: Dict[str, Any]):
        """Manually label an event for testing"""
        self.labeled_events.append(event)
        self.labeled_count += 1

    def get_stats(self) -> Dict[str, Any]:
        return {
            "running": self._running,
            "labeled_count": self.labeled_count,
            "events_buffered": len(self.labeled_events)
        }
