"""
Cloudflare API Connector
Fetches traffic analytics and threat data from Cloudflare
"""

import httpx
import asyncio
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
import logging
import hashlib
import hmac
import time

logger = logging.getLogger(__name__)


class CloudflareConnector:
    def __init__(self, api_token: str, zone_id: str):
        self.api_token = api_token
        self.zone_id = zone_id
        self.base_url = "https://api.cloudflare.com/client/v4"
        self.client: Optional[httpx.AsyncClient] = None
        self.last_poll_time: Optional[datetime] = None
        self.rate_limit_remaining = 1200
        self.rate_limit_reset = 0

    async def initialize(self):
        """Initialize the HTTP client"""
        self.client = httpx.AsyncClient(
            base_url=self.base_url,
            headers={
                "Authorization": f"Bearer {self.api_token}",
                "Content-Type": "application/json"
            },
            timeout=30.0
        )
        logger.info("Cloudflare connector initialized")

    async def close(self):
        """Close the HTTP client"""
        if self.client:
            await self.client.aclose()

    async def get_traffic_analytics(self, since_minutes: int = 5) -> List[Dict[str, Any]]:
        """
        Get recent traffic analytics from Cloudflare

        Args:
            since_minutes: Look back this many minutes

        Returns:
            List of traffic events
        """
        if not self.client:
            await self.initialize()

        try:
            # Calculate time range
            end_time = datetime.utcnow()
            start_time = end_time - timedelta(minutes=since_minutes)

            # Cloudflare Analytics API
            response = await self.client.get(
                f"/zones/{self.zone_id}/analytics/dashboard",
                params={
                    "since": int(start_time.timestamp()),
                    "until": int(end_time.timestamp()),
                    "metrics": "requests,threats,threatScore",
                    "dimensions": "clientCountryName,clientASN,threatType"
                }
            )

            if response.status_code == 200:
                data = response.json()
                if data.get("success"):
                    return self._parse_analytics(data.get("result", {}))
                else:
                    logger.error(f"Cloudflare API error: {data.get('errors')}")
                    return []
            else:
                logger.error(f"Cloudflare HTTP error: {response.status_code}")
                return []

        except Exception as e:
            logger.error(f"Failed to fetch Cloudflare analytics: {e}")
            return []

    async def get_threat_events(self) -> List[Dict[str, Any]]:
        """
        Get recent threat events from Cloudflare

        Returns:
            List of threat events with IP addresses
        """
        if not self.client:
            await self.initialize()

        try:
            # Cloudflare Security Events API
            response = await self.client.get(
                f"/zones/{self.zone_id}/security/events",
                params={
                    "since": int((datetime.utcnow() - timedelta(minutes=5)).timestamp()),
                    "perPage": 100,
                    "page": 1
                }
            )

            if response.status_code == 200:
                data = response.json()
                if data.get("success"):
                    return self._parse_threat_events(data.get("result", []))
                else:
                    logger.error(f"Cloudflare API error: {data.get('errors')}")
                    return []
            else:
                logger.error(f"Cloudflare HTTP error: {response.status_code}")
                return []

        except Exception as e:
            logger.error(f"Failed to fetch threat events: {e}")
            return []

    async def get_firewall_events(self) -> List[Dict[str, Any]]:
        """
        Get firewall events (blocked requests)

        Returns:
            List of firewall events
        """
        if not self.client:
            await self.initialize()

        try:
            response = await self.client.get(
                f"/zones/{self.zone_id}/logs/firewall",
                params={
                    "start": int((datetime.utcnow() - timedelta(minutes=5)).timestamp()),
                    "end": int(datetime.utcnow().timestamp()),
                    "limit": 100
                }
            )

            if response.status_code == 200:
                data = response.json()
                return self._parse_firewall_events(data.get("result", []))
            else:
                logger.error(f"Cloudflare firewall log error: {response.status_code}")
                return []

        except Exception as e:
            logger.error(f"Failed to fetch firewall events: {e}")
            return []

    def _parse_analytics(self, result: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Parse Cloudflare analytics response"""
        events = []

        for row in result.get("timeseries", []):
            for dimension in row.get("dimensions", []):
                if dimension.get("threatType") and dimension.get("threatType") != "none":
                    events.append({
                        "timestamp": row.get("since", datetime.utcnow().isoformat()),
                        "source_country": dimension.get("clientCountryName", "Unknown"),
                        "asn": dimension.get("clientASN", "Unknown"),
                        "threat_type": dimension.get("threatType", "unknown"),
                        "requests": row.get("metrics", {}).get("requests", {}).get("sum", 0),
                        "threats": row.get("metrics", {}).get("threats", {}).get("sum", 0),
                        "threat_score": row.get("metrics", {}).get("threatScore", {}).get("avg", 0)
                    })

        return events

    def _parse_threat_events(self, events: List[Dict]) -> List[Dict[str, Any]]:
        """Parse Cloudflare threat events"""
        parsed = []

        for event in events:
            parsed.append({
                "id": event.get("ruleId", "unknown"),
                "timestamp": event.get("occurredAt", datetime.utcnow().isoformat()),
                "source_ip": event.get("clientIP", "0.0.0.0"),
                "source_country": event.get("clientCountryName", "Unknown"),
                "asn": event.get("clientASN", "Unknown"),
                "isp": event.get("clientISP", "Unknown"),
                "threat_type": event.get("ruleMessage", "unknown"),
                "action": event.get("action", "block"),
                "metadata": {
                    "ray_id": event.get("rayId"),
                    "host": event.get("host"),
                    "uri": event.get("uri")
                }
            })

        return parsed

    def _parse_firewall_events(self, events: List[Dict]) -> List[Dict[str, Any]]:
        """Parse Cloudflare firewall events"""
        parsed = []

        for event in events:
            parsed.append({
                "timestamp": event.get("datetime", datetime.utcnow().isoformat()),
                "source_ip": event.get("clientIP", "0.0.0.0"),
                "source_country": event.get("clientCountryName", "Unknown"),
                "action": event.get("action", "block"),
                "rule_id": event.get("ruleId", "unknown"),
                "metadata": {
                    "ray_id": event.get("rayId"),
                    "host": event.get("host"),
                    "uri": event.get("uri"),
                    "user_agent": event.get("userAgent")
                }
            })

        return parsed

    def update_rate_limit(self, remaining: int, reset: int):
        """Update rate limit tracking"""
        self.rate_limit_remaining = remaining
        self.rate_limit_reset = reset

    def can_make_request(self) -> bool:
        """Check if we can make an API request based on rate limits"""
        if self.rate_limit_remaining <= 10:
            return time.time() < self.rate_limit_reset
        return True

    # === WAF IP Access Rules (Write Operations) ===

    async def create_ip_access_rule(
        self, ip: str, mode: str = "block", notes: str = ""
    ) -> Dict[str, Any]:
        """
        Block, challenge, or whitelist an IP via Cloudflare WAF.

        Args:
            ip: IP address to act on
            mode: "block" | "challenge" | "whitelist"
            notes: Human-readable reason for the rule

        Returns:
            {"success": bool, "result": {...}, "errors": [...]}
        """
        if not self.client:
            await self.initialize()

        try:
            response = await self.client.post(
                f"/zones/{self.zone_id}/firewall/access_rules/rules",
                json={
                    "mode": mode,
                    "configuration": {"target": "ip", "value": ip},
                    "notes": notes,
                },
            )
            data = response.json()
            return {
                "success": data.get("success", False),
                "result": data.get("result"),
                "errors": data.get("errors", []),
            }
        except Exception as e:
            logger.error(f"Failed to create IP access rule: {e}")
            return {"success": False, "errors": [str(e)]}

    async def list_ip_access_rules(self) -> List[Dict[str, Any]]:
        """
        List current IP access rules for the zone.

        Returns:
            List of rule objects from Cloudflare.
        """
        if not self.client:
            await self.initialize()

        try:
            response = await self.client.get(
                f"/zones/{self.zone_id}/firewall/access_rules/rules"
            )
            data = response.json()
            return data.get("result", [])
        except Exception as e:
            logger.error(f"Failed to list IP access rules: {e}")
            return []

    async def delete_ip_access_rule(self, rule_id: str) -> Dict[str, Any]:
        """
        Remove an IP access rule by its ID.

        Returns:
            {"success": bool, "errors": [...]}
        """
        if not self.client:
            await self.initialize()

        try:
            response = await self.client.delete(
                f"/zones/{self.zone_id}/firewall/access_rules/rules/{rule_id}"
            )
            data = response.json()
            return {"success": data.get("success", False), "errors": data.get("errors", [])}
        except Exception as e:
            logger.error(f"Failed to delete IP access rule: {e}")
            return {"success": False, "errors": [str(e)]}
