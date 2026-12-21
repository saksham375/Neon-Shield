"""
Data Pipeline Orchestrator
Coordinates all services for the threat detection pipeline
"""

import asyncio
import uuid
from typing import Dict, Any, Optional, Callable
from datetime import datetime
import logging
import hashlib

from .cloudflare_connector import CloudflareConnector
from .abuseipdb_connector import AbuseIPDBConnector
from .geo_resolver import GeoResolver
from .redis_cache import RedisCacheService, MockRedisCache
from .timescale_db import TimescaleDBService, MockTimescaleDB
from .kafka_producer import KafkaProducerService, MockKafkaProducer
from .ml_classifier import MLClassifier, FallbackPredictor
from .threshold_controller import AdaptiveThresholdController
from .explainer_service import AttackExplainer
from config import settings

logger = logging.getLogger(__name__)

# Feature names for the explainer
FEATURE_NAMES = [
    'packet_rate', 'avg_packet_size', 'syn_ack_ratio', 'unique_ports',
    'protocol_tcp', 'protocol_udp', 'ip_reputation_score',
    'request_frequency', 'user_agent_entropy'
]


class DataPipeline:
    """
    Main data pipeline orchestrator

    Flow:
    1. Ingest raw threats from Cloudflare/AbuseIPDB
    2. Resolve IP geolocation
    3. Check IP reputation
    4. Classify attack type using ML
    5. Store in TimescaleDB
    6. Cache in Redis
    7. Broadcast to WebSocket clients
    """

    def __init__(self, use_mock: bool = False):
        self.use_mock = use_mock

        # Initialize services
        if use_mock:
            self.redis = MockRedisCache()
            self.db = MockTimescaleDB()
            self.producer = MockKafkaProducer()
        else:
            self.redis = RedisCacheService(settings.redis_url)
            self.db = TimescaleDBService(settings.timescale_url)
            self.producer = KafkaProducerService(settings.kafka_bootstrap_servers)

        # API connectors
        self.cloudflare = CloudflareConnector(
            api_token=settings.cloudflare_api_token,
            zone_id=settings.cloudflare_zone_id
        )

        self.abuseipdb = AbuseIPDBConnector(
            api_key=settings.abuseipdb_api_key
        )

        # Geo resolver
        self.geo_resolver = GeoResolver(settings.maxmind_db_path)

        # ML classifier
        self.classifier = MLClassifier(
            model_path=settings.ml_model_path,
            confidence_threshold=settings.ml_confidence_threshold
        )

        # Adaptive threshold controller (NEW)
        self.threshold_controller = AdaptiveThresholdController(
            base_threshold=settings.ml_confidence_threshold
        )

        # Explainable AI service (NEW)
        self.explainer = AttackExplainer(feature_names=FEATURE_NAMES)

        # Callback for broadcasting to WebSocket
        self._broadcast_callback: Optional[Callable] = None

        # Pipeline state
        self._running = False
        self._poll_task: Optional[asyncio.Task] = None

    async def initialize(self):
        """Initialize all services"""
        logger.info("Initializing data pipeline...")

        # Initialize services
        await self.redis.initialize()
        await self.db.initialize()

        if not self.use_mock:
            await self.cloudflare.initialize()
            await self.abuseipdb.initialize()

        self.geo_resolver.initialize()

        # Try to load ML model, fall back to rule-based
        if not self.use_mock:
            await self.classifier.load_model()

        logger.info("Data pipeline initialized")

    async def close(self):
        """Close all services"""
        self._running = False
        if self._poll_task:
            self._poll_task.cancel()

        await self.redis.close()
        await self.db.close()

        if not self.use_mock:
            await self.cloudflare.close()
            await self.abuseipdb.close()

        self.geo_resolver.close()

        logger.info("Data pipeline closed")

    def set_broadcast_callback(self, callback: Callable):
        """Set callback for broadcasting attacks to WebSocket"""
        self._broadcast_callback = callback

    async def start_polling(self, interval_seconds: int = 5):
        """Start polling external APIs"""
        self._running = True
        logger.info(f"Starting API polling (interval: {interval_seconds}s)")

        while self._running:
            try:
                await self._poll_cycle()
                await asyncio.sleep(interval_seconds)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Poll cycle error: {e}")
                await asyncio.sleep(interval_seconds)

    async def _poll_cycle(self):
        """Execute one polling cycle"""
        # Fetch from Cloudflare
        if self.cloudflare.can_make_request():
            events = await self.cloudflare.get_threat_events()
            for event in events:
                await self._process_raw_threat(event)

        # Fetch from AbuseIPDB blacklist (every 10 cycles)
        if hasattr(self, '_poll_count'):
            self._poll_count += 1
        else:
            self._poll_count = 0

        if self._poll_count % 10 == 0 and self.abuseipdb.can_make_request():
            blacklist = await self.abuseipdb.get_blacklist(confidence_minimum=90)
            for item in blacklist:
                await self._process_blacklist_item(item)

    async def _process_raw_threat(self, raw_threat: Dict[str, Any]):
        """
        Process a raw threat event through the pipeline

        Flow:
        raw_threat → resolve_geo → check_reputation → classify → explain → store → broadcast
        """
        try:
            source_ip = raw_threat.get("source_ip", "0.0.0.0")
            target_ip = raw_threat.get("target_ip", "0.0.0.0")

            # Step 1: Resolve geolocation (with caching)
            source_geo = await self._resolve_geo_cached(source_ip)
            target_geo = await self._resolve_geo_cached(target_ip)

            # Step 2: Check IP reputation (with caching)
            reputation = await self._check_reputation_cached(source_ip)

            # Step 3: Extract features for ML
            features = self._extract_features(raw_threat, reputation)

            # Step 4: Classify attack type
            if self.classifier.model:
                attack_type, confidence, probabilities = await self._classify_attack(features)
            else:
                predictor = FallbackPredictor()
                attack_type, confidence, probabilities = predictor.predict(features)

            # Step 5: Check adaptive threshold (NEW)
            threshold = self.threshold_controller.get_current_threshold()
            self.threshold_controller.record_attack()

            if confidence < threshold:
                logger.debug(f"Low confidence ({confidence:.2f} < {threshold:.2f}), skipping")
                return

            # Step 6: Generate explanation (NEW)
            attack_types = ['udp_flood', 'syn_flood', 'http_flood', 'unknown']
            prediction_idx = attack_types.index(attack_type) if attack_type in attack_types else 3

            explanation = self.explainer.explain_classification(
                features=features,
                prediction=prediction_idx,
                confidence=confidence,
                probabilities=probabilities
            )

            # Step 7: Create enriched attack event
            attack_event = self._create_attack_event(
                raw_threat, source_geo, target_geo, attack_type, confidence, probabilities,
                explanation=explanation, threshold=threshold, features=features
            )

            # Step 8: Store in database
            await self.db.store_attack(attack_event)

            # Step 9: Cache in Redis
            await self.redis.store_attack_event(attack_event)
            await self.redis.update_attack_stats(attack_type)
            await self.redis.update_country_stats(
                source_geo.get("country_code", "XX"), attack_type
            )

            # Step 10: Broadcast to WebSocket clients
            if self._broadcast_callback:
                await self._broadcast_callback(attack_event)

            # Step 11: Send to Kafka for further processing
            await self.producer.send_classified_attack(attack_event)

            logger.debug(f"Processed attack: {attack_type} ({confidence:.2f})")

        except Exception as e:
            logger.error(f"Failed to process raw threat: {e}")

    async def _process_blacklist_item(self, item: Dict[str, Any]):
        """Process a blacklisted IP"""
        ip_address = item.get("ip_address")
        confidence_score = item.get("confidence_score", 0)

        if confidence_score >= 90:
            # Create a synthetic attack event
            geo = await self._resolve_geo_cached(ip_address)

            raw_threat = {
                "source_ip": ip_address,
                "target_ip": "0.0.0.0",
                "source_country": geo.get("country_code"),
                "threat_type": "blacklisted_ip",
                "confidence_score": confidence_score
            }

            await self._process_raw_threat(raw_threat)

    async def _resolve_geo_cached(self, ip_address: str) -> Dict[str, Any]:
        """Resolve IP geolocation with Redis caching"""
        # Check Redis cache first
        cached = await self.redis.get_geo(ip_address)
        if cached:
            return cached

        # Resolve using MaxMind
        geo_data = self.geo_resolver.resolve_ip(ip_address)

        # Cache in Redis
        await self.redis.cache_geo(ip_address, geo_data)

        return geo_data

    async def _check_reputation_cached(self, ip_address: str) -> Dict[str, Any]:
        """Check IP reputation with Redis caching"""
        # Check Redis cache first
        cached = await self.redis.get_reputation(ip_address)
        if cached:
            return cached

        # Check AbuseIPDB
        if not self.use_mock and self.abuseipdb.can_make_request():
            reputation = await self.abuseipdb.check_ip(ip_address)
            if reputation:
                # Cache in Redis
                await self.redis.cache_reputation(ip_address, reputation)
                return reputation

        # Default reputation
        return {
            "confidence_score": 0,
            "total_reports": 0,
            "is_whitelisted": False,
            "is_tor": False
        }

    def _extract_features(self, raw_threat: Dict, reputation: Dict) -> Dict[str, Any]:
        """Extract ML features from raw threat and reputation data"""
        return {
            "packet_rate": raw_threat.get("requests", raw_threat.get("volume", 100)),
            "avg_packet_size": raw_threat.get("packet_size", 512),
            "syn_ack_ratio": raw_threat.get("syn_ack_ratio", 0.5),
            "unique_ports": raw_threat.get("unique_ports", 5),
            "protocol_tcp": 1 if raw_threat.get("protocol") == "TCP" else 0,
            "protocol_udp": 1 if raw_threat.get("protocol") == "UDP" else 0,
            "ip_reputation_score": reputation.get("confidence_score", 0) / 100,
            "request_frequency": raw_threat.get("requests", 100),
            "user_agent_entropy": raw_threat.get("user_agent_entropy", 2.0)
        }

    async def _classify_attack(self, features: Dict[str, Any]):
        """Classify attack using ML model"""
        if self.classifier.model:
            import numpy as np

            feature_vector = np.array([
                features.get('packet_rate', 0),
                features.get('avg_packet_size', 0),
                features.get('syn_ack_ratio', 0),
                features.get('unique_ports', 0),
                features.get('protocol_tcp', 0),
                features.get('protocol_udp', 0),
                features.get('ip_reputation_score', 0),
                features.get('request_frequency', 0),
                features.get('user_agent_entropy', 0)
            ]).reshape(1, -1)

            prediction = self.classifier.model.predict(feature_vector)[0]
            probabilities = self.classifier.model.predict_proba(feature_vector)[0]

            attack_types = ['udp_flood', 'syn_flood', 'http_flood', 'unknown']
            attack_type = attack_types[prediction]
            confidence = float(np.max(probabilities))

            return attack_type, confidence, dict(zip(attack_types, probabilities.tolist()))

        # Fallback to rule-based
        predictor = FallbackPredictor()
        return predictor.predict(features)

    def _create_attack_event(
        self,
        raw_threat: Dict,
        source_geo: Dict,
        target_geo: Dict,
        attack_type: str,
        confidence: float,
        probabilities: Dict,
        explanation: Optional[Dict] = None,
        threshold: Optional[float] = None,
        features: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """Create enriched attack event with explainability data"""
        source_ip = raw_threat.get("source_ip", "0.0.0.0")
        target_ip = raw_threat.get("target_ip", "0.0.0.0")

        # Create IP hashes for GDPR compliance
        source_ip_hash = hashlib.sha256(source_ip.encode()).hexdigest()[:16]
        target_ip_hash = hashlib.sha256(target_ip.encode()).hexdigest()[:16]

        # Base event
        event = {
            "id": str(uuid.uuid4()),
            "timestamp": datetime.utcnow().isoformat(),
            "source_ip": source_ip,
            "source_ip_hash": source_ip_hash,
            "source_country": source_geo.get("country_code", "XX"),
            "source_city": source_geo.get("city", "Unknown"),
            "source_lat": source_geo.get("lat", 0.0),
            "source_lng": source_geo.get("lng", 0.0),
            "source_isp": source_geo.get("isp", "Unknown"),
            "target_ip": target_ip,
            "target_ip_hash": target_ip_hash,
            "target_country": target_geo.get("country_code", "XX"),
            "target_city": target_geo.get("city", "Unknown"),
            "target_lat": target_geo.get("lat", 0.0),
            "target_lng": target_geo.get("lng", 0.0),
            "attack_type": attack_type,
            "confidence": confidence,
            "volume_rps": raw_threat.get("requests", raw_threat.get("volume", 100)),
            "packet_size": raw_threat.get("packet_size"),
            "protocol": raw_threat.get("protocol"),
            
            # Explainability fields (NEW)
            "probabilities": probabilities,
            "threshold_used": threshold,
            
            "metadata": {
                "source_isp": source_geo.get("isp"),
                "source_asn": source_geo.get("asn"),
                "threat_type": raw_threat.get("threat_type"),
                "abuse_confidence": raw_threat.get("confidence_score"),
                "total_reports": raw_threat.get("total_reports")
            }
        }

        # Add explanation data if available
        if explanation:
            event["feature_contributions"] = explanation.get("feature_contributions", {})
            event["top_features"] = explanation.get("top_features", [])
            event["explanation_text"] = explanation.get("explanation_text", "")

        # Add raw features to metadata for debugging
        if features:
            event["metadata"]["raw_features"] = features

        return event

    async def inject_test_attack(self, attack_data: Optional[Dict] = None):
        """Inject a test attack for development"""
        if attack_data is None:
            import random

            source_countries = [
                {"code": "US", "lat": 39.8283, "lng": -98.5795},
                {"code": "CN", "lat": 35.8617, "lng": 104.1954},
                {"code": "RU", "lat": 61.5240, "lng": 105.3188},
                {"code": "BR", "lat": -14.2350, "lng": -51.9253},
                {"code": "DE", "lat": 51.1657, "lng": 10.4515},
                {"code": "IN", "lat": 20.5937, "lng": 78.9629},
            ]

            target_countries = [
                {"code": "US", "lat": 37.7749, "lng": -122.4194},
                {"code": "GB", "lat": 51.5074, "lng": -0.1278},
                {"code": "FR", "lat": 48.8566, "lng": 2.3522},
                {"code": "JP", "lat": 35.6762, "lng": 139.6503},
                {"code": "AU", "lat": -33.8688, "lng": 151.2093},
            ]

            source = random.choice(source_countries)
            target = random.choice(target_countries)

            attack_data = {
                "source_ip": f"{random.randint(1, 255)}.{random.randint(0, 255)}.{random.randint(0, 255)}.{random.randint(0, 255)}",
                "target_ip": f"{random.randint(1, 255)}.{random.randint(0, 255)}.{random.randint(0, 255)}.{random.randint(0, 255)}",
                "source_lat": source["lat"] + random.uniform(-5, 5),
                "source_lng": source["lng"] + random.uniform(-5, 5),
                "target_lat": target["lat"] + random.uniform(-5, 5),
                "target_lng": target["lng"] + random.uniform(-5, 5),
                "requests": random.randint(100, 10000),
                "protocol": random.choice(["TCP", "UDP"]),
                "syn_ack_ratio": random.uniform(0, 1),
                "unique_ports": random.randint(1, 100),
                "packet_size": random.randint(64, 1500),
                "user_agent_entropy": random.uniform(0, 4)
            }

        await self._process_raw_threat(attack_data)

    def get_stats(self) -> Dict[str, Any]:
        """Get pipeline statistics"""
        return {
            "running": self._running,
            "producer": self.producer.get_stats(),
            "redis": self.redis.get_cache_stats(),
            "geo_cache": self.geo_resolver.get_cache_stats()
        }
