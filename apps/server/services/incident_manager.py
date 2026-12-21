"""Incident Tracking System — SOC Console lifecycle management"""

import json
import time
import logging
from typing import List, Optional, Dict, Any
from datetime import datetime

logger = logging.getLogger(__name__)


class IncidentManager:
    """
    In-memory + Redis incident tracking.

    Storage:
      - incidents:ids         -> Sorted set (score = created_at timestamp)
      - incidents:{id}        -> JSON incident data
    """

    def __init__(self, redis_client=None):
        self.redis = redis_client
        self._incidents: Dict[str, Dict] = {}
        self._counter = 0

    async def create_incident(
        self,
        title: str,
        severity: str = "MEDIUM",
        created_by: str = "system",
        attack_ids: Optional[List[str]] = None,
        source_countries: Optional[List[str]] = None,
        attack_types: Optional[List[str]] = None,
        volume_peak: int = 0,
        description: str = "",
    ) -> Dict[str, Any]:
        """Create a new incident"""
        self._counter += 1
        now = datetime.utcnow()
        incident_id = f"INC-{now.strftime('%Y-%m-%d')}-{self._counter:03d}"

        incident = {
            "id": incident_id,
            "title": title,
            "severity": severity,
            "status": "OPEN",
            "created_at": now.isoformat() + "Z",
            "updated_at": now.isoformat() + "Z",
            "created_by": created_by,
            "attack_ids": attack_ids or [],
            "source_countries": source_countries or [],
            "attack_types": attack_types or [],
            "volume_peak": volume_peak,
            "description": description,
            "timeline": [
                {
                    "timestamp": now.isoformat() + "Z",
                    "actor": created_by,
                    "action": "created",
                    "detail": f"Incident created: {title}",
                }
            ],
        }

        self._incidents[incident_id] = incident

        # Persist to Redis if available
        if self.redis and hasattr(self.redis, "client") and self.redis.client:
            try:
                await self.redis.client.zadd(
                    "incidents:ids", {incident_id: time.time()}
                )
                await self.redis.client.set(
                    f"incidents:{incident_id}", json.dumps(incident)
                )
            except Exception as e:
                logger.warning(f"Failed to persist incident to Redis: {e}")

        logger.info(f"Incident created: {incident_id} - {title}")
        return incident

    async def list_incidents(
        self,
        status: Optional[str] = None,
        severity: Optional[str] = None,
        limit: int = 50,
    ) -> List[Dict]:
        """List incidents with optional filters"""
        incidents = list(self._incidents.values())

        if status:
            incidents = [i for i in incidents if i["status"] == status]
        if severity:
            incidents = [i for i in incidents if i["severity"] == severity]

        incidents.sort(key=lambda x: x["created_at"], reverse=True)
        return incidents[:limit]

    async def get_incident(self, incident_id: str) -> Optional[Dict]:
        """Get incident by ID"""
        return self._incidents.get(incident_id)

    async def update_incident(
        self, incident_id: str, updates: Dict[str, Any]
    ) -> Optional[Dict]:
        """Update incident fields"""
        incident = self._incidents.get(incident_id)
        if not incident:
            return None

        now = datetime.utcnow().isoformat() + "Z"
        actor = updates.pop("actor", "system")

        if "status" in updates and updates["status"] != incident["status"]:
            incident["timeline"].append(
                {
                    "timestamp": now,
                    "actor": actor,
                    "action": "status_change",
                    "detail": f"Status changed: {incident['status']} -> {updates['status']}",
                }
            )

        if "severity" in updates and updates["severity"] != incident["severity"]:
            incident["timeline"].append(
                {
                    "timestamp": now,
                    "actor": actor,
                    "action": "severity_change",
                    "detail": f"Severity changed: {incident['severity']} -> {updates['severity']}",
                }
            )

        incident.update(updates)
        incident["updated_at"] = now

        if self.redis and hasattr(self.redis, "client") and self.redis.client:
            try:
                await self.redis.client.set(
                    f"incidents:{incident_id}", json.dumps(incident)
                )
            except Exception as e:
                logger.warning(f"Failed to persist incident update: {e}")

        return incident

    async def add_event(
        self,
        incident_id: str,
        actor: str = "system",
        action: str = "comment",
        detail: str = "",
    ) -> Optional[Dict]:
        """Add timeline event to incident"""
        incident = self._incidents.get(incident_id)
        if not incident:
            return None

        now = datetime.utcnow().isoformat() + "Z"
        event = {"timestamp": now, "actor": actor, "action": action, "detail": detail}
        incident["timeline"].append(event)
        incident["updated_at"] = now

        if self.redis and hasattr(self.redis, "client") and self.redis.client:
            try:
                await self.redis.client.set(
                    f"incidents:{incident_id}", json.dumps(incident)
                )
            except Exception as e:
                logger.warning(f"Failed to persist incident event: {e}")

        return incident

    async def delete_incident(self, incident_id: str) -> bool:
        """Archive (delete) incident"""
        if incident_id in self._incidents:
            del self._incidents[incident_id]

            if self.redis and hasattr(self.redis, "client") and self.redis.client:
                try:
                    await self.redis.client.zrem("incidents:ids", incident_id)
                    await self.redis.client.delete(f"incidents:{incident_id}")
                except Exception as e:
                    logger.warning(f"Failed to delete incident from Redis: {e}")

            return True
        return False
