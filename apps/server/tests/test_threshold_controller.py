"""
Unit tests for Adaptive Threshold Controller
"""
import pytest
from datetime import datetime, timedelta
import sys
import os

# Add the apps/server directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'apps', 'server'))

from services.threshold_controller import AdaptiveThresholdController, ThreatLevel


class TestAdaptiveThresholdController:
    """Test cases for AdaptiveThresholdController"""

    def test_initialization(self):
        """Test controller initialization with default values"""
        controller = AdaptiveThresholdController(base_threshold=0.7)
        assert controller.base_threshold == 0.7
        assert controller.current_threat_level == ThreatLevel.LOW
        assert controller.recent_attack_count == 0
        assert controller.last_attack_time is None

    def test_threat_level_update(self):
        """Test threat level updates"""
        controller = AdaptiveThresholdController(base_threshold=0.7)
        
        # Initial state
        assert controller.current_threat_level == ThreatLevel.LOW
        
        # Update to HIGH
        controller.update_threat_level(ThreatLevel.HIGH)
        assert controller.current_threat_level == ThreatLevel.HIGH
        
        # Update to CRITICAL
        controller.update_threat_level(ThreatLevel.CRITICAL)
        assert controller.current_threat_level == ThreatLevel.CRITICAL

    def test_threshold_decreases_with_threat_level(self):
        """Test that threshold decreases as threat level increases"""
        controller = AdaptiveThresholdController(base_threshold=0.7)
        
        # Get threshold at LOW
        low_threshold = controller.get_current_threshold()
        
        # Update to HIGH
        controller.update_threat_level(ThreatLevel.HIGH)
        high_threshold = controller.get_current_threshold()
        
        # Update to CRITICAL
        controller.update_threat_level(ThreatLevel.CRITICAL)
        critical_threshold = controller.get_current_threshold()
        
        # Thresholds should decrease
        assert critical_threshold < high_threshold < low_threshold

    def test_velocity_affects_threshold(self):
        """Test that attack velocity affects threshold"""
        controller = AdaptiveThresholdController(base_threshold=0.7)
        
        # Get threshold without attacks
        threshold_without_velocity = controller.get_current_threshold()
        
        # Simulate many attacks (high velocity)
        for _ in range(150):
            controller.record_attack()
        
        # Get threshold with high velocity
        threshold_with_velocity = controller.get_current_threshold()
        
        # Threshold should be lower with high velocity
        assert threshold_with_velocity < threshold_without_velocity

    def test_record_attack_updates_count(self):
        """Test that recording attacks updates the count"""
        controller = AdaptiveThresholdController(base_threshold=0.7)
        
        assert controller.recent_attack_count == 0
        
        controller.record_attack()
        assert controller.recent_attack_count == 1
        
        controller.record_attack()
        assert controller.recent_attack_count == 2

    def test_should_classify(self):
        """Test should_classify method"""
        controller = AdaptiveThresholdController(base_threshold=0.7)
        
        # High confidence should classify
        assert controller.should_classify(0.9) is True
        
        # Low confidence should not classify (at LOW threat level)
        controller.update_threat_level(ThreatLevel.LOW)
        assert controller.should_classify(0.5) is False
        
        # Same low confidence should classify at HIGH threat level
        controller.update_threat_level(ThreatLevel.HIGH)
        # At HIGH, threshold is 0.7 * 0.6 = 0.42, so 0.5 should pass
        assert controller.should_classify(0.5) is True

    def test_get_status(self):
        """Test get_status method"""
        controller = AdaptiveThresholdController(base_threshold=0.7)
        controller.update_threat_level(ThreatLevel.HIGH)
        
        status = controller.get_status()
        
        assert 'current_threshold' in status
        assert 'base_threshold' in status
        assert 'threat_level' in status
        assert 'recent_attack_velocity' in status
        assert status['base_threshold'] == 0.7
        assert status['threat_level'] == 'HIGH'

    def test_threshold_clamped_to_valid_range(self):
        """Test that threshold is clamped to valid range"""
        # Very high base threshold
        controller = AdaptiveThresholdController(base_threshold=0.95)
        controller.update_threat_level(ThreatLevel.LOW)  # 1.15x multiplier
        
        threshold = controller.get_current_threshold()
        assert threshold <= 0.95  # Should be clamped
        
        # Very low base threshold
        controller2 = AdaptiveThresholdController(base_threshold=0.1)
        controller2.update_threat_level(ThreatLevel.CRITICAL)  # 0.4x multiplier
        
        threshold2 = controller2.get_current_threshold()
        assert threshold2 >= 0.1  # Should be clamped


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
