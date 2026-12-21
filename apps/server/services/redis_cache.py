"""
Redis Cache Service
Caches IP-to-Coordinate mappings and attack statistics
"""

import json
import asyncio
from typing import Dict, Any, Optional, List
import redis.asyncio as aioredis
import logging
import time

logger = logging.getLogger(__name__)


class RedisCacheService:
    def __init__(self, redis_url: str = "redis://localhost:6379"):
        self.redis_url = redis_url
        self.client: Optional[aioredis.Redis] = None
        self.default_ttl = 3600  # 1 hour
        self.geo_cache_ttl = 86400  # 24 hours for geo data
        self.stats_ttl = 60  # 1 minute for live stats

    async def initialize(self):
        """Initialize Redis connection"""
        try:
            self.client = aioredis.from_url(
                self.redis_url,
                encoding="utf-8",
                decode_responses=True,
                socket_connect_timeout=5,
                socket_timeout=5,
                retry_on_timeout=True
            )
            # Test connection
            await self.client.ping()
            logger.info(f"Redis connected: {self.redis_url}")
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            raise

    async def close(self):
        """Close Redis connection"""
        if self.client:
            await self.client.close()
            logger.info("Redis connection closed")

    # === IP Geolocation Cache ===

    async def cache_geo(self, ip_address: str, geo_data: Dict[str, Any]) -> bool:
        """Cache IP geolocation data"""
        if not self.client:
            return False

        try:
            key = f"geo:{ip_address}"
            await self.client.setex(
                key,
                self.geo_cache_ttl,
                json.dumps(geo_data)
            )
            return True
        except Exception as e:
            logger.error(f"Failed to cache geo data: {e}")
            return False

    async def get_geo(self, ip_address: str) -> Optional[Dict[str, Any]]:
        """Get cached geolocation data"""
        if not self.client:
            return None

        try:
            key = f"geo:{ip_address}"
            data = await self.client.get(key)
            if data:
                return json.loads(data)
            return None
        except Exception as e:
            logger.error(f"Failed to get geo data: {e}")
            return None

    # === IP Reputation Cache ===

    async def cache_reputation(self, ip_address: str, reputation_data: Dict[str, Any]) -> bool:
        """Cache IP reputation data"""
        if not self.client:
            return False

        try:
            key = f"reputation:{ip_address}"
            await self.client.setex(
                key,
                self.default_ttl,
                json.dumps(reputation_data)
            )
            return True
        except Exception as e:
            logger.error(f"Failed to cache reputation: {e}")
            return False

    async def get_reputation(self, ip_address: str) -> Optional[Dict[str, Any]]:
        """Get cached reputation data"""
        if not self.client:
            return None

        try:
            key = f"reputation:{ip_address}"
            data = await self.client.get(key)
            if data:
                return json.loads(data)
            return None
        except Exception as e:
            logger.error(f"Failed to get reputation: {e}")
            return None

    # === Attack Statistics Cache ===

    async def update_attack_stats(self, attack_type: str, count: int = 1) -> bool:
        """Update attack statistics"""
        if not self.client:
            return False

        try:
            # Increment attack counter
            await self.client.incrby(f"stats:attacks:{attack_type}", count)
            await self.client.incrby("stats:total_attacks", count)

            # Update timestamp
            await self.client.set("stats:last_attack", time.time())

            return True
        except Exception as e:
            logger.error(f"Failed to update stats: {e}")
            return False

    async def get_attack_stats(self) -> Dict[str, Any]:
        """Get current attack statistics"""
        if not self.client:
            return {}

        try:
            stats = {
                "total_attacks": int(await self.client.get("stats:total_attacks") or 0),
                "udp_floods": int(await self.client.get("stats:attacks:udp_flood") or 0),
                "syn_floods": int(await self.client.get("stats:attacks:syn_flood") or 0),
                "http_floods": int(await self.client.get("stats:attacks:http_flood") or 0),
                "last_attack": await self.client.get("stats:last_attack")
            }
            return stats
        except Exception as e:
            logger.error(f"Failed to get stats: {e}")
            return {}

    async def get_active_threats(self, window_seconds: int = 60) -> int:
        """Get number of attacks in the last N seconds"""
        if not self.client:
            return 0

        try:
            # Get all attack timestamps from the sorted set
            min_time = time.time() - window_seconds
            count = await self.client.zcount("attacks:timeline", min_time, "+inf")
            return count
        except Exception as e:
            logger.error(f"Failed to get active threats: {e}")
            return 0

    # === Attack Event Storage ===

    async def store_attack_event(self, attack_data: Dict[str, Any]) -> bool:
        """Store attack event in Redis"""
        if not self.client:
            return False

        try:
            # Add to timeline sorted set
            timestamp = time.time()
            attack_id = attack_data.get("id", str(timestamp))
            await self.client.zadd(
                "attacks:timeline",
                {attack_id: timestamp}
            )

            # Store full attack data
            await self.client.setex(
                f"attack:{attack_id}",
                self.default_ttl,
                json.dumps(attack_data)
            )

            # Trim old events (keep last 10000)
            await self.client.zremrangebyrank("attacks:timeline", 0, -10001)

            return True
        except Exception as e:
            logger.error(f"Failed to store attack event: {e}")
            return False

    async def get_recent_attacks(self, count: int = 50) -> List[Dict[str, Any]]:
        """Get recent attack events"""
        if not self.client:
            return []

        try:
            # Get attack IDs from timeline
            attack_ids = await self.client.zrevrange("attacks:timeline", 0, count - 1)

            attacks = []
            for attack_id in attack_ids:
                data = await self.client.get(f"attack:{attack_id}")
                if data:
                    attacks.append(json.loads(data))

            return attacks
        except Exception as e:
            logger.error(f"Failed to get recent attacks: {e}")
            return []

    # === Country Statistics ===

    async def update_country_stats(self, country_code: str, attack_type: str) -> bool:
        """Update country-specific attack statistics"""
        if not self.client:
            return False

        try:
            # Increment country counter
            await self.client.hincrby("stats:countries", country_code, 1)

            # Increment country-attack type counter
            await self.client.hincrby(f"stats:countries:{country_code}", attack_type, 1)

            return True
        except Exception as e:
            logger.error(f"Failed to update country stats: {e}")
            return False

    async def get_top_countries(self, count: int = 10) -> List[Dict[str, Any]]:
        """Get top attacked countries"""
        if not self.client:
            return []

        try:
            # Get all countries with counts
            countries = await self.client.hgetall("stats:countries")

            # Sort by count
            sorted_countries = sorted(
                countries.items(),
                key=lambda x: int(x[1]),
                reverse=True
            )[:count]

            return [
                {"country": code, "count": int(count)}
                for code, count in sorted_countries
            ]
        except Exception as e:
            logger.error(f"Failed to get top countries: {e}")
            return []

    # === Rate Limiting ===

    async def check_rate_limit(self, key: str, limit: int, window: int) -> bool:
        """
        Check rate limit using sliding window

        Args:
            key: Rate limit key
            limit: Maximum requests
            window: Time window in seconds

        Returns:
            True if within limit
        """
        if not self.client:
            return True

        try:
            current = await self.client.get(f"ratelimit:{key}")
            if current and int(current) >= limit:
                return False

            pipe = self.client.pipeline()
            pipe.incr(f"ratelimit:{key}")
            pipe.expire(f"ratelimit:{key}", window)
            await pipe.execute()

            return True
        except Exception as e:
            logger.error(f"Rate limit check failed: {e}")
            return True

    # === Utility Methods ===

    async def flush_all(self):
        """Flush all cached data (use with caution)"""
        if self.client:
            await self.client.flushall()
            logger.warning("Redis cache flushed")

    def get_cache_stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        return {
            "redis_url": self.redis_url,
            "default_ttl": self.default_ttl,
            "geo_cache_ttl": self.geo_cache_ttl
        }


class MockRedisCache:
    """
    Mock Redis cache for development/testing
    Uses in-memory dictionaries instead of Redis
    """

    def __init__(self):
        self.geo_cache: Dict[str, Dict] = {}
        self.reputation_cache: Dict[str, Dict] = {}
        self.attack_events: List[Dict] = []
        self.stats: Dict[str, int] = {
            "total_attacks": 0,
            "udp_floods": 0,
            "syn_floods": 0,
            "http_floods": 0
        }
        self.countries: Dict[str, int] = {}

    async def initialize(self):
        logger.info("Mock Redis cache initialized")

    async def close(self):
        pass

    async def cache_geo(self, ip_address: str, geo_data: Dict[str, Any]) -> bool:
        self.geo_cache[ip_address] = geo_data
        return True

    async def get_geo(self, ip_address: str) -> Optional[Dict[str, Any]]:
        return self.geo_cache.get(ip_address)

    async def cache_reputation(self, ip_address: str, reputation_data: Dict[str, Any]) -> bool:
        self.reputation_cache[ip_address] = reputation_data
        return True

    async def get_reputation(self, ip_address: str) -> Optional[Dict[str, Any]]:
        return self.reputation_cache.get(ip_address)

    async def update_attack_stats(self, attack_type: str, count: int = 1) -> bool:
        self.stats["total_attacks"] += count
        self.stats[f"{attack_type}s"] = self.stats.get(f"{attack_type}s", 0) + count
        return True

    async def get_attack_stats(self) -> Dict[str, Any]:
        return self.stats.copy()

    async def store_attack_event(self, attack_data: Dict[str, Any]) -> bool:
        self.attack_events.append(attack_data)
        if len(self.attack_events) > 1000:
            self.attack_events = self.attack_events[-1000:]
        return True

    async def get_recent_attacks(self, count: int = 50) -> List[Dict[str, Any]]:
        return self.attack_events[-count:]

    async def update_country_stats(self, country_code: str, attack_type: str) -> bool:
        self.countries[country_code] = self.countries.get(country_code, 0) + 1
        return True

    async def get_top_countries(self, count: int = 10) -> List[Dict[str, Any]]:
        sorted_countries = sorted(
            self.countries.items(),
            key=lambda x: x[1],
            reverse=True
        )[:count]
        return [{"country": c, "count": n} for c, n in sorted_countries]

    def get_cache_stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        return {
            "geo_cached": len(self.geo_cache),
            "reputation_cached": len(self.reputation_cache),
            "attack_events": len(self.attack_events)
        }
