"""
TimescaleDB Service
Time-series storage for attack events and analytics
"""

import asyncio
import asyncpg
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
import logging
import json

logger = logging.getLogger(__name__)


class TimescaleDBService:
    def __init__(self, database_url: str):
        self.database_url = database_url
        self.pool: Optional[asyncpg.Pool] = None

    async def initialize(self):
        """Initialize connection pool and create tables"""
        try:
            self.pool = await asyncpg.create_pool(
                self.database_url,
                min_size=2,
                max_size=10,
                command_timeout=60
            )

            # Create tables if they don't exist
            await self._create_tables()

            logger.info(f"TimescaleDB connected: {self.database_url}")
        except Exception as e:
            logger.error(f"Failed to connect to TimescaleDB: {e}")
            raise

    async def close(self):
        """Close connection pool"""
        if self.pool:
            await self.pool.close()
            logger.info("TimescaleDB connection closed")

    async def _create_tables(self):
        """Create database tables"""
        async with self.pool.acquire() as conn:
            # Create attacks table
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS attacks (
                    id UUID PRIMARY KEY,
                    timestamp TIMESTAMPTZ NOT NULL,
                    source_ip VARCHAR(45),
                    source_ip_hash VARCHAR(64),
                    source_country VARCHAR(2),
                    source_city VARCHAR(255),
                    source_lat DOUBLE PRECISION,
                    source_lng DOUBLE PRECISION,
                    source_isp VARCHAR(255),
                    target_ip VARCHAR(45),
                    target_ip_hash VARCHAR(64),
                    target_country VARCHAR(2),
                    target_city VARCHAR(255),
                    target_lat DOUBLE PRECISION,
                    target_lng DOUBLE PRECISION,
                    attack_type VARCHAR(50) NOT NULL,
                    confidence DOUBLE PRECISION NOT NULL,
                    volume_rps INTEGER,
                    packet_size INTEGER,
                    protocol VARCHAR(10),
                    metadata JSONB,
                    created_at TIMESTAMPTZ DEFAULT NOW()
                )
            """)

            # Convert to hypertable if TimescaleDB is available
            try:
                await conn.execute("""
                    SELECT create_hypertable('attacks', 'timestamp', if_not_exists => TRUE)
                """)
                logger.info("TimescaleDB hypertable created")
            except Exception as e:
                logger.warning(f"TimescaleDB hypertable creation skipped: {e}")

            # Create index on timestamp
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_attacks_timestamp 
                ON attacks (timestamp DESC)
            """)

            # Create index on attack_type
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_attacks_type 
                ON attacks (attack_type)
            """)

            # Create index on source_country
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_attacks_source_country 
                ON attacks (source_country)
            """)

            # Create index on confidence
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_attacks_confidence 
                ON attacks (confidence DESC)
            """)

            logger.info("Database tables created/verified")

    async def store_attack(self, attack_data: Dict[str, Any]) -> bool:
        """
        Store attack event in TimescaleDB

        Args:
            attack_data: Attack event data

        Returns:
            True if stored successfully
        """
        if not self.pool:
            logger.error("TimescaleDB not initialized")
            return False

        try:
            async with self.pool.acquire() as conn:
                await conn.execute("""
                    INSERT INTO attacks (
                        id, timestamp, source_ip, source_ip_hash, source_country,
                        source_city, source_lat, source_lng, source_isp,
                        target_ip, target_ip_hash, target_country, target_city,
                        target_lat, target_lng, attack_type, confidence,
                        volume_rps, packet_size, protocol, metadata
                    ) VALUES (
                        $1, $2, $3, $4, $5, $6, $7, $8, $9, $10,
                        $11, $12, $13, $14, $15, $16, $17, $18, $19, $20, $21
                    )
                """,
                    attack_data.get("id"),
                    attack_data.get("timestamp"),
                    attack_data.get("source_ip"),
                    attack_data.get("source_ip_hash"),
                    attack_data.get("source_country"),
                    attack_data.get("source_city"),
                    attack_data.get("source_lat"),
                    attack_data.get("source_lng"),
                    attack_data.get("source_isp"),
                    attack_data.get("target_ip"),
                    attack_data.get("target_ip_hash"),
                    attack_data.get("target_country"),
                    attack_data.get("target_city"),
                    attack_data.get("target_lat"),
                    attack_data.get("target_lng"),
                    attack_data.get("attack_type"),
                    attack_data.get("confidence"),
                    attack_data.get("volume_rps"),
                    attack_data.get("packet_size"),
                    attack_data.get("protocol"),
                    json.dumps(attack_data.get("metadata", {}))
                )

            return True
        except Exception as e:
            logger.error(f"Failed to store attack: {e}")
            return False

    async def store_batch(self, attacks: List[Dict[str, Any]]) -> int:
        """
        Store multiple attack events

        Args:
            attacks: List of attack events

        Returns:
            Number of attacks stored
        """
        if not self.pool:
            return 0

        stored_count = 0
        async with self.pool.acquire() as conn:
            async with conn.transaction():
                for attack in attacks:
                    try:
                        await conn.execute("""
                            INSERT INTO attacks (
                                id, timestamp, source_ip, source_ip_hash, source_country,
                                source_city, source_lat, source_lng, source_isp,
                                target_ip, target_ip_hash, target_country, target_city,
                                target_lat, target_lng, attack_type, confidence,
                                volume_rps, packet_size, protocol, metadata
                            ) VALUES (
                                $1, $2, $3, $4, $5, $6, $7, $8, $9, $10,
                                $11, $12, $13, $14, $15, $16, $17, $18, $19, $20, $21
                            )
                        """,
                            attack.get("id"),
                            attack.get("timestamp"),
                            attack.get("source_ip"),
                            attack.get("source_ip_hash"),
                            attack.get("source_country"),
                            attack.get("source_city"),
                            attack.get("source_lat"),
                            attack.get("source_lng"),
                            attack.get("source_isp"),
                            attack.get("target_ip"),
                            attack.get("target_ip_hash"),
                            attack.get("target_country"),
                            attack.get("target_city"),
                            attack.get("target_lat"),
                            attack.get("target_lng"),
                            attack.get("attack_type"),
                            attack.get("confidence"),
                            attack.get("volume_rps"),
                            attack.get("packet_size"),
                            attack.get("protocol"),
                            json.dumps(attack.get("metadata", {}))
                        )
                        stored_count += 1
                    except Exception as e:
                        logger.error(f"Failed to store attack in batch: {e}")

        return stored_count

    async def get_recent_attacks(
        self,
        limit: int = 50,
        attack_type: Optional[str] = None,
        min_confidence: Optional[float] = None
    ) -> List[Dict[str, Any]]:
        """
        Get recent attacks from database

        Args:
            limit: Maximum number of results
            attack_type: Filter by attack type
            min_confidence: Minimum confidence score

        Returns:
            List of attack events
        """
        if not self.pool:
            return []

        try:
            async with self.pool.acquire() as conn:
                query = "SELECT * FROM attacks WHERE 1=1"
                params = []

                if attack_type:
                    params.append(attack_type)
                    query += f" AND attack_type = ${len(params)}"

                if min_confidence is not None:
                    params.append(min_confidence)
                    query += f" AND confidence >= ${len(params)}"

                query += " ORDER BY timestamp DESC"
                params.append(limit)
                query += f" LIMIT ${len(params)}"

                rows = await conn.fetch(query, *params)
                return [dict(row) for row in rows]

        except Exception as e:
            logger.error(f"Failed to get recent attacks: {e}")
            return []

    async def get_attack_stats(self, hours: int = 24) -> Dict[str, Any]:
        """
        Get attack statistics for a time period

        Args:
            hours: Number of hours to look back

        Returns:
            Statistics dictionary
        """
        if not self.pool:
            return {}

        try:
            async with self.pool.acquire() as conn:
                # Total attacks
                total = await conn.fetchval("""
                    SELECT COUNT(*) FROM attacks 
                    WHERE timestamp > NOW() - INTERVAL '%s hours'
                """, hours)

                # By type
                by_type = await conn.fetch("""
                    SELECT attack_type, COUNT(*) as count
                    FROM attacks 
                    WHERE timestamp > NOW() - INTERVAL '%s hours'
                    GROUP BY attack_type
                """, hours)

                # By country
                by_country = await conn.fetch("""
                    SELECT source_country, COUNT(*) as count
                    FROM attacks 
                    WHERE timestamp > NOW() - INTERVAL '%s hours'
                    GROUP BY source_country
                    ORDER BY count DESC
                    LIMIT 10
                """, hours)

                # Average confidence
                avg_confidence = await conn.fetchval("""
                    SELECT AVG(confidence) FROM attacks 
                    WHERE timestamp > NOW() - INTERVAL '%s hours'
                """, hours)

                return {
                    "total_attacks": total,
                    "by_type": {row["attack_type"]: row["count"] for row in by_type},
                    "top_source_countries": [
                        {"country": row["source_country"], "count": row["count"]}
                        for row in by_country
                    ],
                    "avg_confidence": float(avg_confidence) if avg_confidence else 0,
                    "period_hours": hours
                }

        except Exception as e:
            logger.error(f"Failed to get attack stats: {e}")
            return {}

    async def get_attack_timeline(
        self,
        start_time: datetime,
        end_time: datetime,
        interval: str = "1 hour"
    ) -> List[Dict[str, Any]]:
        """
        Get attack timeline for charting

        Args:
            start_time: Start of time range
            end_time: End of time range
            interval: Time bucket interval

        Returns:
            Timeline data
        """
        if not self.pool:
            return []

        try:
            async with self.pool.acquire() as conn:
                rows = await conn.fetch("""
                    SELECT 
                        time_bucket('1 hour', timestamp) as bucket,
                        attack_type,
                        COUNT(*) as count
                    FROM attacks 
                    WHERE timestamp BETWEEN $1 AND $2
                    GROUP BY bucket, attack_type
                    ORDER BY bucket
                """, start_time, end_time)

                return [dict(row) for row in rows]

        except Exception as e:
            logger.error(f"Failed to get attack timeline: {e}")
            return []

    async def anonymize_old_ips(self, days: int = 30):
        """
        Anonymize IP addresses older than N days (GDPR compliance)

        Args:
            days: Anonymize IPs older than this many days
        """
        if not self.pool:
            return

        try:
            async with self.pool.acquire() as conn:
                # Hash old IPs
                await conn.execute("""
                    UPDATE attacks 
                    SET source_ip_hash = MD5(source_ip),
                        target_ip_hash = MD5(target_ip),
                        source_ip = NULL,
                        target_ip = NULL
                    WHERE timestamp < NOW() - INTERVAL '%s days'
                    AND source_ip IS NOT NULL
                """, days)

                logger.info(f"Anonymized IPs older than {days} days")

        except Exception as e:
            logger.error(f"Failed to anonymize IPs: {e}")

    async def compress_old_data(self, days: int = 7):
        """
        Compress old data using TimescaleDB compression

        Args:
            days: Compress data older than this many days
        """
        if not self.pool:
            return

        try:
            async with self.pool.acquire() as conn:
                # Enable compression if not already enabled
                await conn.execute("""
                    ALTER TABLE attacks SET (
                        timescaledb.compress,
                        timescaledb.compress_segmentby = 'attack_type',
                        timescaledb.compress_orderby = 'timestamp DESC'
                    )
                """)

                # Compress old chunks
                await conn.execute("""
                    SELECT compress_chunks(
                        (SELECT chunk_name FROM timescaledb_information.chunks 
                         WHERE hypertable_name = 'attacks' 
                         AND range_end < NOW() - INTERVAL '%s days'
                         LIMIT 1)
                    )
                """, days)

                logger.info(f"Compressed data older than {days} days")

        except Exception as e:
            logger.warning(f"Compression skipped: {e}")


class MockTimescaleDB:
    """
    Mock TimescaleDB for development/testing
    Uses in-memory storage
    """

    def __init__(self):
        self.attacks: List[Dict[str, Any]] = []
        self.max_size = 10000

    async def initialize(self):
        logger.info("Mock TimescaleDB initialized")

    async def close(self):
        pass

    async def store_attack(self, attack_data: Dict[str, Any]) -> bool:
        self.attacks.append(attack_data)
        if len(self.attacks) > self.max_size:
            self.attacks = self.attacks[-self.max_size:]
        return True

    async def store_batch(self, attacks: List[Dict[str, Any]]) -> int:
        self.attacks.extend(attacks)
        if len(self.attacks) > self.max_size:
            self.attacks = self.attacks[-self.max_size:]
        return len(attacks)

    async def get_recent_attacks(self, limit: int = 50, **kwargs) -> List[Dict[str, Any]]:
        return self.attacks[-limit:]

    async def get_attack_stats(self, hours: int = 24) -> Dict[str, Any]:
        return {
            "total_attacks": len(self.attacks),
            "by_type": {},
            "top_source_countries": [],
            "avg_confidence": 0.85,
            "period_hours": hours
        }
