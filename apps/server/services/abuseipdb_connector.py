"""
AbuseIPDB API Connector
Fetches IP reputation data and confidence scores
"""

import httpx
import asyncio
from typing import Dict, Any, List, Optional
from datetime import datetime
import logging
import time

logger = logging.getLogger(__name__)


class AbuseIPDBConnector:
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "https://api.abuseipdb.com/api/v2"
        self.client: Optional[httpx.AsyncClient] = None
        self.daily_limit = 1000
        self.requests_today = 0
        self.last_request_time = 0
        self.min_request_interval = 0.1  # 100ms between requests

    async def initialize(self):
        """Initialize the HTTP client"""
        self.client = httpx.AsyncClient(
            base_url=self.base_url,
            headers={
                "Key": self.api_key,
                "Accept": "application/json"
            },
            timeout=30.0
        )
        logger.info("AbuseIPDB connector initialized")

    async def close(self):
        """Close the HTTP client"""
        if self.client:
            await self.client.aclose()

    async def check_ip(self, ip_address: str) -> Optional[Dict[str, Any]]:
        """
        Check a single IP address

        Args:
            ip_address: IP to check

        Returns:
            IP reputation data or None if failed
        """
        if not self.client:
            await self.initialize()

        if not self.can_make_request():
            logger.warning("AbuseIPDB rate limit reached")
            return None

        try:
            # Rate limiting
            elapsed = time.time() - self.last_request_time
            if elapsed < self.min_request_interval:
                await asyncio.sleep(self.min_request_interval - elapsed)

            response = await self.client.get(
                "/check",
                params={
                    "ipAddress": ip_address,
                    "maxAgeInDays": 90,
                    "verbose": ""
                }
            )

            self.last_request_time = time.time()
            self.requests_today += 1

            if response.status_code == 200:
                data = response.json()
                if data.get("data"):
                    return self._parse_check_result(data["data"])
                else:
                    logger.error(f"AbuseIPDB API error: {data.get('errors')}")
                    return None
            elif response.status_code == 429:
                logger.warning("AbuseIPDB rate limit exceeded")
                return None
            else:
                logger.error(f"AbuseIPDB HTTP error: {response.status_code}")
                return None

        except Exception as e:
            logger.error(f"Failed to check IP: {e}")
            return None

    async def check_batch(self, ip_addresses: List[str]) -> List[Dict[str, Any]]:
        """
        Check multiple IP addresses (max 100)

        Args:
            ip_addresses: List of IPs to check

        Returns:
            List of IP reputation data
        """
        if not self.client:
            await self.initialize()

        if not self.can_make_request():
            logger.warning("AbuseIPDB rate limit reached")
            return []

        # AbuseIPDB batch limit is 100
        ip_addresses = ip_addresses[:100]

        try:
            response = await self.client.post(
                "/check-batch",
                json={"ips": ip_addresses}
            )

            self.last_request_time = time.time()
            self.requests_today += 1

            if response.status_code == 200:
                data = response.json()
                results = []
                for item in data.get("data", []):
                    results.append(self._parse_check_result(item))
                return results
            else:
                logger.error(f"AbuseIPDB batch error: {response.status_code}")
                return []

        except Exception as e:
            logger.error(f"Failed to batch check IPs: {e}")
            return []

    async def get_blacklist(self, confidence_minimum: int = 90) -> List[Dict[str, Any]]:
        """
        Get the AbuseIPDB blacklist

        Args:
            confidence_minimum: Minimum confidence score (0-100)

        Returns:
            List of blacklisted IPs
        """
        if not self.client:
            await self.initialize()

        if not self.can_make_request():
            logger.warning("AbuseIPDB rate limit reached")
            return []

        try:
            response = await self.client.get(
                "/blacklist",
                params={
                    "confidenceMinimum": confidence_minimum,
                    "limit": 10000
                }
            )

            self.last_request_time = time.time()
            self.requests_today += 1

            if response.status_code == 200:
                data = response.json()
                return self._parse_blacklist(data.get("data", []))
            else:
                logger.error(f"AbuseIPDB blacklist error: {response.status_code}")
                return []

        except Exception as e:
            logger.error(f"Failed to get blacklist: {e}")
            return []

    def _parse_check_result(self, data: Dict) -> Dict[str, Any]:
        """Parse single IP check result"""
        return {
            "ip_address": data.get("ipAddress"),
            "country_code": data.get("countryCode"),
            "country_name": data.get("countryName", "Unknown"),
            "isp": data.get("isp", "Unknown"),
            "domain": data.get("domain"),
            "usage_type": data.get("usageType", "Unknown"),
            "confidence_score": data.get("abuseConfidenceScore", 0),
            "total_reports": data.get("totalReports", 0),
            "num_distinct_users": data.get("numDistinctUsers", 0),
            "last_reported_at": data.get("lastReportedAt"),
            "is_tor": data.get("isTor", False),
            "is_whitelisted": data.get("isWhitelisted", False),
            "is_public": data.get("isPublic", True),
            "is_reserved": data.get("isReserved", False),
            "metadata": {
                "isp": data.get("isp"),
                "domain": data.get("domain"),
                "usage_type": data.get("usageType")
            }
        }

    def _parse_blacklist(self, data: List[Dict]) -> List[Dict[str, Any]]:
        """Parse blacklist response"""
        results = []

        for item in data:
            results.append({
                "ip_address": item.get("ipAddress"),
                "country_code": item.get("countryCode"),
                "confidence_score": item.get("abuseConfidenceScore", 0),
                "total_reports": item.get("totalReports", 0),
                "last_reported_at": item.get("lastReportedAt")
            })

        return results

    def can_make_request(self) -> bool:
        """Check if we can make an API request"""
        if self.requests_today >= self.daily_limit:
            return False
        return True

    def get_usage_stats(self) -> Dict[str, Any]:
        """Get current usage statistics"""
        return {
            "requests_today": self.requests_today,
            "daily_limit": self.daily_limit,
            "remaining": self.daily_limit - self.requests_today
        }
