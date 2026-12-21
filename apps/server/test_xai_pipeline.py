"""
Integration test for XAI and Adaptive Thresholding
Run: python test_xai_pipeline.py
"""
import asyncio
import sys
import os

# Add the apps/server directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'apps', 'server'))

from services.pipeline import DataPipeline
from services.threshold_controller import ThreatLevel


async def test_xai_integration():
    """Test the full XAI pipeline"""
    print("=" * 60)
    print("Testing XAI & Adaptive Threshold Integration")
    print("=" * 60)
    
    # Initialize pipeline in mock mode
    pipeline = DataPipeline(use_mock=True)
    await pipeline.initialize()
    
    # Test 1: Adaptive Threshold
    print("\n[Test 1] Adaptive Threshold Controller")
    print("-" * 40)
    
    # Default threshold
    threshold_low = pipeline.threshold_controller.get_current_threshold()
    print(f"  LOW threat threshold: {threshold_low:.3f}")
    
    # Update to HIGH
    pipeline.threshold_controller.update_threat_level(ThreatLevel.HIGH)
    threshold_high = pipeline.threshold_controller.get_current_threshold()
    print(f"  HIGH threat threshold: {threshold_high:.3f}")
    
    # Update to CRITICAL
    pipeline.threshold_controller.update_threat_level(ThreatLevel.CRITICAL)
    threshold_critical = pipeline.threshold_controller.get_current_threshold()
    print(f"  CRITICAL threat threshold: {threshold_critical:.3f}")
    
    assert threshold_critical < threshold_high < threshold_low
    print("  ✓ Thresholds decrease with threat level")
    
    # Test 2: Attack Explanation
    print("\n[Test 2] Attack Explanation")
    print("-" * 40)
    
    test_features = {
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
    
    explanation = pipeline.explainer.explain_classification(
        features=test_features,
        prediction=0,  # udp_flood
        confidence=0.94,
        probabilities={'udp_flood': 0.94, 'syn_flood': 0.04, 'http_flood': 0.01, 'unknown': 0.01}
    )
    
    print(f"  Attack Type: {explanation['attack_name']}")
    print(f"  Confidence: {explanation['confidence']*100:.0f}%")
    print(f"  Explanation: {explanation['explanation_text']}")
    print(f"\n  Top Features:")
    for feature in explanation['top_features']:
        print(f"    - {feature['display_name']}: {feature['value']:.1f} "
              f"({feature['direction']}, {feature['impact']})")
    
    assert explanation['attack_type'] == 'udp_flood'
    assert len(explanation['top_features']) > 0
    print("\n  ✓ Explanation generated successfully")
    
    # Test 3: Inject Test Attack with XAI
    print("\n[Test 3] Test Attack Injection with XAI")
    print("-" * 40)
    
    attacks_received = []
    
    def on_attack(attack):
        attacks_received.append(attack)
    
    pipeline.set_broadcast_callback(on_attack)
    
    # Inject test attack
    await pipeline.inject_test_attack()
    
    if attacks_received:
        attack = attacks_received[0]
        print(f"  Attack ID: {attack.get('id', 'N/A')}")
        print(f"  Type: {attack.get('attack_type', 'N/A')}")
        print(f"  Confidence: {attack.get('confidence', 0)*100:.0f}%")
        print(f"  Threshold Used: {attack.get('threshold_used', 'N/A')}")
        print(f"  Probabilities: {attack.get('probabilities', {})}")
        print(f"  Explanation: {attack.get('explanation_text', 'N/A')[:80]}...")
        print(f"  Top Features: {len(attack.get('top_features', []))} features")
        print("\n  ✓ Attack enriched with XAI data")
        
        # Verify all explainability fields exist
        assert 'probabilities' in attack
        assert 'feature_contributions' in attack
        assert 'top_features' in attack
        assert 'explanation_text' in attack
        assert 'threshold_used' in attack
    else:
        print("  ⚠ No attack received (may need mock mode adjustment)")
    
    # Test 4: Velocity Tracking
    print("\n[Test 4] Velocity Tracking")
    print("-" * 40)
    
    # Reset threshold controller
    pipeline.threshold_controller.update_threat_level(ThreatLevel.LOW)
    
    # Record multiple attacks
    for i in range(25):
        pipeline.threshold_controller.record_attack()
    
    status = pipeline.threshold_controller.get_status()
    print(f"  Recent attack velocity: {status['recent_attack_velocity']}")
    print(f"  Current threshold: {status['current_threshold']}")
    
    # Threshold should be lower due to velocity
    threshold_with_velocity = pipeline.threshold_controller.get_current_threshold()
    pipeline.threshold_controller.recent_attack_count = 0
    threshold_without_velocity = pipeline.threshold_controller.get_current_threshold()
    
    print(f"  Threshold with velocity: {threshold_with_velocity:.3f}")
    print(f"  Threshold without velocity: {threshold_without_velocity:.3f}")
    
    assert threshold_with_velocity < threshold_without_velocity
    print("  ✓ Velocity affects threshold correctly")
    
    # Cleanup
    await pipeline.close()
    
    print("\n" + "=" * 60)
    print("All tests passed! ✓")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(test_xai_integration())
