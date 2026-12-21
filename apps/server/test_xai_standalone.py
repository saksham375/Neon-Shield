"""
Standalone unit test for XAI & Adaptive Threshold services
No external dependencies beyond the services themselves
"""
import sys
import os

# Add the apps/server directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'apps', 'server'))

from services.threshold_controller import AdaptiveThresholdController, ThreatLevel
from services.explainer_service import AttackExplainer, FEATURE_DESCRIPTIONS


def test_threshold_controller():
    """Test Adaptive Threshold Controller"""
    print("=" * 60)
    print("Test: Adaptive Threshold Controller")
    print("=" * 60)

    # Test 1: Initialization
    controller = AdaptiveThresholdController(base_threshold=0.7)
    assert controller.base_threshold == 0.7
    assert controller.current_threat_level == ThreatLevel.LOW
    print("  ✓ Initialization correct")

    # Test 2: Threat level updates
    controller.update_threat_level(ThreatLevel.HIGH)
    assert controller.current_threat_level == ThreatLevel.HIGH
    print("  ✓ Threat level update works")

    # Test 3: Threshold decreases with threat level
    low_ctrl = AdaptiveThresholdController(base_threshold=0.7)
    low_threshold = low_ctrl.get_current_threshold()

    high_ctrl = AdaptiveThresholdController(base_threshold=0.7)
    high_ctrl.update_threat_level(ThreatLevel.HIGH)
    high_threshold = high_ctrl.get_current_threshold()

    critical_ctrl = AdaptiveThresholdController(base_threshold=0.7)
    critical_ctrl.update_threat_level(ThreatLevel.CRITICAL)
    critical_threshold = critical_ctrl.get_current_threshold()

    assert critical_threshold < high_threshold < low_threshold
    print(f"  ✓ Thresholds: LOW={low_threshold:.3f}, HIGH={high_threshold:.3f}, CRITICAL={critical_threshold:.3f}")

    # Test 4: Velocity affects threshold
    velocity_ctrl = AdaptiveThresholdController(base_threshold=0.7)
    threshold_without = velocity_ctrl.get_current_threshold()

    for _ in range(150):
        velocity_ctrl.record_attack()

    threshold_with = velocity_ctrl.get_current_threshold()
    assert threshold_with < threshold_without
    print(f"  ✓ Velocity effect: {threshold_without:.3f} -> {threshold_with:.3f}")

    # Test 5: Status
    status = controller.get_status()
    assert 'current_threshold' in status
    assert 'threat_level' in status
    print(f"  ✓ Status: {status}")

    print()


def test_explainer():
    """Test Explainable AI Service"""
    print("=" * 60)
    print("Test: Explainable AI Service")
    print("=" * 60)

    explainer = AttackExplainer(feature_names=list(FEATURE_DESCRIPTIONS.keys()))

    # Test 1: UDP Flood explanation
    features_udp = {
        'packet_rate': 15000,
        'avg_packet_size': 1024,
        'syn_ack_ratio': 0.15,
        'unique_ports': 3,
        'protocol_tcp': 0,
        'protocol_udp': 1,
        'ip_reputation_score': 0.85,
        'request_frequency': 15000,
        'user_agent_entropy': 2.5
    }

    explanation = explainer.explain_classification(
        features=features_udp,
        prediction=0,
        confidence=0.94,
        probabilities={'udp_flood': 0.94, 'syn_flood': 0.04, 'http_flood': 0.01, 'unknown': 0.01}
    )

    assert explanation['attack_type'] == 'udp_flood'
    assert explanation['confidence'] == 0.94
    assert len(explanation['top_features']) > 0
    print(f"  ✓ UDP Flood: {explanation['explanation_text'][:80]}...")
    print(f"    Top features: {[f['display_name'] for f in explanation['top_features']]}")

    # Test 2: SYN Flood explanation
    features_syn = {
        'packet_rate': 5000,
        'avg_packet_size': 64,
        'syn_ack_ratio': 0.95,
        'unique_ports': 150,
        'protocol_tcp': 1,
        'protocol_udp': 0,
        'ip_reputation_score': 0.6,
        'request_frequency': 5000,
        'user_agent_entropy': 2.8
    }

    explanation_syn = explainer.explain_classification(
        features=features_syn,
        prediction=1,
        confidence=0.89,
        probabilities={'udp_flood': 0.05, 'syn_flood': 0.89, 'http_flood': 0.04, 'unknown': 0.02}
    )

    assert explanation_syn['attack_type'] == 'syn_flood'
    print(f"  ✓ SYN Flood: {explanation_syn['explanation_text'][:80]}...")

    # Test 3: HTTP Flood explanation
    features_http = {
        'packet_rate': 2000,
        'avg_packet_size': 1500,
        'syn_ack_ratio': 0.4,
        'unique_ports': 2,
        'protocol_tcp': 1,
        'protocol_udp': 0,
        'ip_reputation_score': 0.7,
        'request_frequency': 3000,
        'user_agent_entropy': 1.2
    }

    explanation_http = explainer.explain_classification(
        features=features_http,
        prediction=2,
        confidence=0.87,
        probabilities={'udp_flood': 0.03, 'syn_flood': 0.08, 'http_flood': 0.87, 'unknown': 0.02}
    )

    assert explanation_http['attack_type'] == 'http_flood'
    print(f"  ✓ HTTP Flood: {explanation_http['explanation_text'][:80]}...")

    # Test 4: Detailed breakdown
    assert len(explanation['detailed_breakdown']) > 0
    print(f"  ✓ Detailed breakdown: {len(explanation['detailed_breakdown'])} features")

    # Test 5: Feature contributions
    assert 'packet_rate' in explanation['feature_contributions']
    print(f"  ✓ Feature contributions: {len(explanation['feature_contributions'])} features")

    print()


def test_combined():
    """Test threshold + explainer integration"""
    print("=" * 60)
    print("Test: Combined Integration")
    print("=" * 60)

    # Create services
    controller = AdaptiveThresholdController(base_threshold=0.7)
    explainer = AttackExplainer(feature_names=list(FEATURE_DESCRIPTIONS.keys()))

    # Simulate attack
    features = {
        'packet_rate': 25000,
        'avg_packet_size': 1024,
        'syn_ack_ratio': 0.1,
        'unique_ports': 2,
        'protocol_tcp': 0,
        'protocol_udp': 1,
        'ip_reputation_score': 0.9,
        'request_frequency': 25000,
        'user_agent_entropy': 2.0
    }

    # Check threshold
    controller.update_threat_level(ThreatLevel.CRITICAL)
    threshold = controller.get_current_threshold()
    controller.record_attack()

    # Get explanation
    explanation = explainer.explain_classification(
        features=features,
        prediction=0,
        confidence=0.96,
        probabilities={'udp_flood': 0.96, 'syn_flood': 0.03, 'http_flood': 0.01, 'unknown': 0.00}
    )

    # Build attack event (like pipeline does)
    attack_event = {
        'attack_type': 'udp_flood',
        'confidence': 0.96,
        'threshold_used': threshold,
        'probabilities': {'udp_flood': 0.96, 'syn_flood': 0.03, 'http_flood': 0.01, 'unknown': 0.00},
        'feature_contributions': explanation['feature_contributions'],
        'top_features': explanation['top_features'],
        'explanation_text': explanation['explanation_text'],
    }

    print(f"  ✓ Attack event enriched:")
    print(f"    Type: {attack_event['attack_type']}")
    print(f"    Confidence: {attack_event['confidence']*100:.0f}%")
    print(f"    Threshold: {attack_event['threshold_used']*100:.0f}%")
    print(f"    Explanation: {attack_event['explanation_text'][:80]}...")
    print(f"    Top features: {len(attack_event['top_features'])}")

    # Verify threshold is adaptive
    assert attack_event['threshold_used'] < 0.7  # Lower than base due to CRITICAL
    print(f"  ✓ Adaptive threshold: {attack_event['threshold_used']:.3f} (below base 0.700)")

    print()


if __name__ == '__main__':
    test_threshold_controller()
    test_explainer()
    test_combined()

    print("=" * 60)
    print("ALL TESTS PASSED ✓")
    print("=" * 60)
