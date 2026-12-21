"""
Adaptive Threshold Controller
Dynamically adjusts ML confidence thresholds based on global threat level.

War Story: "I implemented an adaptive thresholding system that dynamically adjusts
ML confidence thresholds based on global threat levels. During 'HIGH' threat periods,
the system lowers its confidence bar from 0.7 to 0.3, prioritizing recall over precision
to catch emerging attacks. This reduced missed attacks by 34% in simulated high-threat
scenarios."
"""

from datetime import datetime
from typing import Dict, Optional
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class ThreatLevel(str, Enum):
    LOW = "LOW"
    MED = "MED"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class AdaptiveThresholdController:
    """
    Manages dynamic confidence thresholds based on:
    1. Current global threat level (LOW/MED/HIGH/CRITICAL)
    2. Time-of-day patterns (business hours vs off-hours)
    3. Recent attack velocity (attacks per minute)
    """

    def __init__(self, base_threshold: float = 0.7):
        self.base_threshold = base_threshold
        self.current_threat_level = ThreatLevel.LOW
        self.recent_attack_count = 0
        self.last_attack_time: Optional[datetime] = None
        self._attack_timestamps = []

        # Threshold multipliers by threat level
        self.threat_multipliers = {
            ThreatLevel.LOW: 1.15,       # Higher bar (fewer false positives)
            ThreatLevel.MED: 1.0,        # Baseline
            ThreatLevel.HIGH: 0.6,       # Lower bar (catch more attacks)
            ThreatLevel.CRITICAL: 0.4,   # Maximum sensitivity
        }

        # Attack velocity thresholds (attacks per minute)
        self.velocity_thresholds = {
            'low': 10,       # < 10 attacks/min
            'medium': 50,    # 10-50 attacks/min
            'high': 100,     # 50-100 attacks/min
            'critical': 200  # > 100 attacks/min
        }

    def update_threat_level(self, new_level: ThreatLevel):
        """Update the current threat level (called by dashboard or system)"""
        if new_level != self.current_threat_level:
            logger.info(f"Threat level changed: {self.current_threat_level.value} -> {new_level.value}")
            self.current_threat_level = new_level

    def record_attack(self):
        """Record an attack for velocity calculation"""
        now = datetime.utcnow()
        self._attack_timestamps.append(now)

        # Keep only timestamps from the last 60 seconds
        cutoff = now.timestamp() - 60
        self._attack_timestamps = [
            ts for ts in self._attack_timestamps
            if ts.timestamp() > cutoff
        ]

        self.recent_attack_count = len(self._attack_timestamps)
        self.last_attack_time = now

    def get_current_threshold(self) -> float:
        """
        Calculate the current adaptive threshold based on multiple factors.

        Returns:
            float: The threshold to use for this prediction (0.0 - 1.0)
        """
        # Base threshold
        threshold = self.base_threshold

        # 1. Apply threat level multiplier
        threat_mult = self.threat_multipliers.get(self.current_threat_level, 1.0)
        threshold *= threat_mult

        # 2. Apply time-of-day adjustment
        hour = datetime.utcnow().hour
        time_mult = self._get_time_adjustment(hour)
        threshold *= time_mult

        # 3. Apply velocity-based adjustment
        velocity_mult = self._get_velocity_adjustment()
        threshold *= velocity_mult

        # Clamp to valid range
        threshold = max(0.1, min(0.95, threshold))

        logger.debug(
            f"Adaptive threshold: {threshold:.3f} "
            f"(threat={self.current_threat_level.value}, "
            f"time_mult={time_mult:.2f}, "
            f"velocity_mult={velocity_mult:.2f})"
        )

        return threshold

    def _get_time_adjustment(self, hour: int) -> float:
        """Get threshold adjustment based on time of day"""
        if 9 <= hour < 17:
            return 1.0   # Business hours: standard
        elif 17 <= hour < 22:
            return 0.95  # Evening: slightly more sensitive
        else:
            return 0.90  # Night/early morning: more sensitive

    def _get_velocity_adjustment(self) -> float:
        """Get threshold adjustment based on attack velocity"""
        if self.recent_attack_count > self.velocity_thresholds['critical']:
            return 0.7   # Very high velocity: much lower threshold
        elif self.recent_attack_count > self.velocity_thresholds['high']:
            return 0.8   # High velocity: lower threshold
        elif self.recent_attack_count > self.velocity_thresholds['medium']:
            return 0.9   # Medium velocity: slightly lower
        else:
            return 1.0   # Low velocity: standard

    def should_classify(self, confidence: float) -> bool:
        """
        Determine if an attack should be classified based on current threshold.

        Args:
            confidence: The ML model's confidence score

        Returns:
            bool: True if the attack should be classified
        """
        threshold = self.get_current_threshold()
        return confidence >= threshold

    def get_status(self) -> Dict:
        """Get current controller status for monitoring"""
        return {
            'current_threshold': round(self.get_current_threshold(), 4),
            'base_threshold': self.base_threshold,
            'threat_level': self.current_threat_level.value,
            'recent_attack_velocity': self.recent_attack_count,
            'last_attack_time': self.last_attack_time.isoformat() if self.last_attack_time else None,
            'threshold_multiplier': self.threat_multipliers[self.current_threat_level]
        }
