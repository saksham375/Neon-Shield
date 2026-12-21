"""
Unit tests for Explainable AI Service
"""
import pytest
import sys
import os

# Add the apps/server directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'apps', 'server'))

from services.explainer_service import AttackExplainer, FEATURE_DESCRIPTIONS


class TestAttackExplainer:
    """Test cases for AttackExplainer"""

    def test_initialization(self):
        """Test explainer initialization"""
        feature_names = ['packet_rate', 'syn_ack_ratio', 'protocol_udp']
        explainer = AttackExplainer(feature_names=feature_names)
        assert len(explainer.feature_names) == 3

    def test_explain_classification_udp_flood(self):
        """Test explanation for UDP flood classification"""
        explainer = AttackExplainer(feature_names=list(FEATURE_DESCRIPTIONS.keys()))
        
        features = {
            'packet_rate': 15000,  # Very high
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
            features=features,
            prediction=0,  # udp_flood
            confidence=0.94,
            probabilities={'udp_flood': 0.94, 'syn_flood': 0.04, 'http_flood': 0.01, 'unknown': 0.01}
        )
        
        assert explanation['attack_type'] == 'udp_flood'
        assert explanation['confidence'] == 0.94
        assert 'explanation_text' in explanation
        assert 'top_features' in explanation
        assert 'feature_contributions' in explanation
        assert len(explanation['top_features']) > 0
        
        # Top features should include packet_rate (high value)
        top_feature_names = [f['name'] for f in explanation['top_features']]
        assert 'packet_rate' in top_feature_names

    def test_explain_classification_syn_flood(self):
        """Test explanation for SYN flood classification"""
        explainer = AttackExplainer(feature_names=list(FEATURE_DESCRIPTIONS.keys()))
        
        features = {
            'packet_rate': 5000,
            'avg_packet_size': 64,
            'syn_ack_ratio': 0.95,  # Very high
            'unique_ports': 150,    # Very high
            'protocol_tcp': 1,
            'protocol_udp': 0,
            'ip_reputation_score': 0.6,
            'request_frequency': 5000,
            'user_agent_entropy': 2.8
        }
        
        explanation = explainer.explain_classification(
            features=features,
            prediction=1,  # syn_flood
            confidence=0.89,
            probabilities={'udp_flood': 0.05, 'syn_flood': 0.89, 'http_flood': 0.04, 'unknown': 0.02}
        )
        
        assert explanation['attack_type'] == 'syn_flood'
        assert 'SYN/ACK Ratio' in explanation['explanation_text'] or 'Unique Ports' in explanation['explanation_text']

    def test_explain_classification_http_flood(self):
        """Test explanation for HTTP flood classification"""
        explainer = AttackExplainer(feature_names=list(FEATURE_DESCRIPTIONS.keys()))
        
        features = {
            'packet_rate': 2000,
            'avg_packet_size': 1500,
            'syn_ack_ratio': 0.4,
            'unique_ports': 2,
            'protocol_tcp': 1,
            'protocol_udp': 0,
            'ip_reputation_score': 0.7,
            'request_frequency': 3000,  # Very high
            'user_agent_entropy': 1.2    # Low (bot-like)
        }
        
        explanation = explainer.explain_classification(
            features=features,
            prediction=2,  # http_flood
            confidence=0.87,
            probabilities={'udp_flood': 0.03, 'syn_flood': 0.08, 'http_flood': 0.87, 'unknown': 0.02}
        )
        
        assert explanation['attack_type'] == 'http_flood'
        assert 'Request Frequency' in explanation['explanation_text'] or 'User-Agent Entropy' in explanation['explanation_text']

    def test_top_features_sorted_by_contribution(self):
        """Test that top features are sorted by absolute contribution"""
        explainer = AttackExplainer(feature_names=list(FEATURE_DESCRIPTIONS.keys()))
        
        features = {
            'packet_rate': 10000,
            'avg_packet_size': 512,
            'syn_ack_ratio': 0.5,
            'unique_ports': 5,
            'protocol_tcp': 0,
            'protocol_udp': 1,
            'ip_reputation_score': 0.3,
            'request_frequency': 10000,
            'user_agent_entropy': 2.0
        }
        
        explanation = explainer.explain_classification(
            features=features,
            prediction=0,
            confidence=0.9,
            probabilities={'udp_flood': 0.9, 'syn_flood': 0.05, 'http_flood': 0.03, 'unknown': 0.02}
        )
        
        top_features = explanation['top_features']
        if len(top_features) > 1:
            # Check that contributions are sorted by absolute value
            for i in range(len(top_features) - 1):
                assert abs(top_features[i]['contribution']) >= abs(top_features[i+1]['contribution'])

    def test_feature_impact_levels(self):
        """Test that feature impact levels are correctly assigned"""
        explainer = AttackExplainer(feature_names=list(FEATURE_DESCRIPTIONS.keys()))
        
        # Very high packet rate should be HIGH impact
        features = {
            'packet_rate': 50000,  # Extremely high
            'avg_packet_size': 512,
            'syn_ack_ratio': 0.5,
            'unique_ports': 5,
            'protocol_tcp': 0,
            'protocol_udp': 1,
            'ip_reputation_score': 0.5,
            'request_frequency': 50000,
            'user_agent_entropy': 2.0
        }
        
        explanation = explainer.explain_classification(
            features=features,
            prediction=0,
            confidence=0.95,
            probabilities={'udp_flood': 0.95, 'syn_flood': 0.03, 'http_flood': 0.01, 'unknown': 0.01}
        )
        
        # Find packet_rate in top features
        for feature in explanation['top_features']:
            if feature['name'] == 'packet_rate':
                assert feature['impact'] == 'HIGH'
                break

    def test_detailed_breakdown(self):
        """Test that detailed breakdown is generated"""
        explainer = AttackExplainer(feature_names=list(FEATURE_DESCRIPTIONS.keys()))
        
        features = {
            'packet_rate': 5000,
            'avg_packet_size': 512,
            'syn_ack_ratio': 0.5,
            'unique_ports': 5,
            'protocol_tcp': 0,
            'protocol_udp': 1,
            'ip_reputation_score': 0.5,
            'request_frequency': 5000,
            'user_agent_entropy': 2.0
        }
        
        explanation = explainer.explain_classification(
            features=features,
            prediction=0,
            confidence=0.85,
            probabilities={'udp_flood': 0.85, 'syn_flood': 0.1, 'http_flood': 0.03, 'unknown': 0.02}
        )
        
        assert 'detailed_breakdown' in explanation
        assert len(explanation['detailed_breakdown']) > 0
        
        # Check breakdown structure
        for item in explanation['detailed_breakdown']:
            assert 'feature' in item
            assert 'display_name' in item
            assert 'value' in item
            assert 'contribution' in item
            assert 'severity' in item

    def test_explanation_text_format(self):
        """Test that explanation text is properly formatted"""
        explainer = AttackExplainer(feature_names=list(FEATURE_DESCRIPTIONS.keys()))
        
        features = {
            'packet_rate': 10000,
            'avg_packet_size': 512,
            'syn_ack_ratio': 0.5,
            'unique_ports': 5,
            'protocol_tcp': 0,
            'protocol_udp': 1,
            'ip_reputation_score': 0.5,
            'request_frequency': 10000,
            'user_agent_entropy': 2.0
        }
        
        explanation = explainer.explain_classification(
            features=features,
            prediction=0,
            confidence=0.92,
            probabilities={'udp_flood': 0.92, 'syn_flood': 0.05, 'http_flood': 0.02, 'unknown': 0.01}
        )
        
        text = explanation['explanation_text']
        assert isinstance(text, str)
        assert len(text) > 0
        assert '92%' in text  # Should include confidence percentage


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
