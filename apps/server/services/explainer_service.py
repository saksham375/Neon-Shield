"""
Explainable AI Service
Provides per-instance explanations for ML classifications.

War Story: "Security analysts need to understand *why* an attack was classified
a certain way. I integrated feature contribution analysis to provide human-readable
explanations. The Entity Inspector now shows: 'High UDP packet rate (+400%) and
abnormal TCP SYN/ACK ratio drove this classification.' This transformed the ML model
from a black box into a trusted advisor."
"""

import numpy as np
from typing import Dict, List, Any, Tuple, Optional
import logging

logger = logging.getLogger(__name__)

# Feature names and their human-readable descriptions
FEATURE_DESCRIPTIONS = {
    'packet_rate': {
        'name': 'Packet Rate',
        'description': 'Number of packets per second',
        'unit': 'pps',
        'normal_range': (100, 1000),
        'high_threshold': 5000,
        'low_threshold': 50
    },
    'avg_packet_size': {
        'name': 'Avg Packet Size',
        'description': 'Average size of network packets',
        'unit': 'bytes',
        'normal_range': (64, 1500),
        'high_threshold': 2000,
        'low_threshold': 32
    },
    'syn_ack_ratio': {
        'name': 'SYN/ACK Ratio',
        'description': 'Ratio of SYN to ACK packets (TCP handshake)',
        'unit': 'ratio',
        'normal_range': (0.1, 0.5),
        'high_threshold': 0.8,
        'low_threshold': 0.05
    },
    'unique_ports': {
        'name': 'Unique Ports',
        'description': 'Number of distinct destination ports targeted',
        'unit': 'ports',
        'normal_range': (1, 20),
        'high_threshold': 50,
        'low_threshold': 1
    },
    'protocol_tcp': {
        'name': 'TCP Protocol',
        'description': 'Whether TCP protocol was used',
        'unit': 'binary',
        'normal_range': (0, 1),
        'high_threshold': 1,
        'low_threshold': 0
    },
    'protocol_udp': {
        'name': 'UDP Protocol',
        'description': 'Whether UDP protocol was used',
        'unit': 'binary',
        'normal_range': (0, 1),
        'high_threshold': 1,
        'low_threshold': 0
    },
    'ip_reputation_score': {
        'name': 'IP Reputation',
        'description': 'AbuseIPDB confidence score (0-100 normalized)',
        'unit': 'score',
        'normal_range': (0, 0.3),
        'high_threshold': 0.7,
        'low_threshold': 0.1
    },
    'request_frequency': {
        'name': 'Request Frequency',
        'description': 'HTTP request rate per second',
        'unit': 'req/s',
        'normal_range': (10, 200),
        'high_threshold': 1000,
        'low_threshold': 5
    },
    'user_agent_entropy': {
        'name': 'User-Agent Entropy',
        'description': 'Shannon entropy of User-Agent string (randomness)',
        'unit': 'entropy',
        'normal_range': (2.0, 4.0),
        'high_threshold': 5.0,
        'low_threshold': 1.0
    }
}

# Attack type descriptions
ATTACK_TYPE_EXPLANATIONS = {
    'udp_flood': {
        'name': 'UDP Flood',
        'description': 'Volumetric attack using UDP packets to overwhelm bandwidth',
        'key_indicators': ['packet_rate', 'protocol_udp'],
        'typical_patterns': [
            'High packet rate (>5000 pps)',
            'UDP protocol flag set',
            'Large packet sizes'
        ]
    },
    'syn_flood': {
        'name': 'SYN Flood',
        'description': 'State exhaustion attack exploiting TCP handshake',
        'key_indicators': ['syn_ack_ratio', 'unique_ports'],
        'typical_patterns': [
            'High SYN/ACK ratio (>0.8)',
            'Many unique ports targeted',
            'TCP protocol flag set'
        ]
    },
    'http_flood': {
        'name': 'HTTP Flood',
        'description': 'Application-layer attack targeting web servers',
        'key_indicators': ['request_frequency', 'user_agent_entropy'],
        'typical_patterns': [
            'High request frequency (>100 req/s)',
            'Low User-Agent entropy (bot-like)',
            'TCP protocol flag set'
        ]
    },
    'unknown': {
        'name': 'Unknown',
        'description': 'Attack type could not be determined with confidence',
        'key_indicators': [],
        'typical_patterns': []
    }
}


class AttackExplainer:
    """
    Generates human-readable explanations for ML classifications.

    Uses a combination of:
    1. Feature contribution analysis (simplified SHAP-like approach)
    2. Pattern matching against known attack signatures
    3. Natural language generation
    """

    def __init__(self, feature_names: List[str]):
        self.feature_names = feature_names
        self.feature_descriptions = FEATURE_DESCRIPTIONS

    def explain_classification(
        self,
        features: Dict[str, float],
        prediction: int,
        confidence: float,
        probabilities: Dict[str, float]
    ) -> Dict[str, Any]:
        """
        Generate a comprehensive explanation for an attack classification.

        Args:
            features: Dictionary of feature values
            prediction: Predicted class index (0-3)
            confidence: Model confidence score
            probabilities: Per-class probability distribution

        Returns:
            Dictionary with explanation data
        """
        attack_types = ['udp_flood', 'syn_flood', 'http_flood', 'unknown']
        attack_type = attack_types[prediction] if prediction < len(attack_types) else 'unknown'

        # 1. Calculate feature contributions
        contributions = self._calculate_contributions(features, attack_type)

        # 2. Identify top contributing features
        top_features = self._identify_top_features(contributions, features, top_n=3)

        # 3. Generate human-readable explanation
        explanation_text = self._generate_explanation_text(
            attack_type, top_features, confidence, features
        )

        # 4. Generate detailed breakdown
        detailed_breakdown = self._generate_detailed_breakdown(
            features, contributions, attack_type
        )

        return {
            'attack_type': attack_type,
            'attack_name': ATTACK_TYPE_EXPLANATIONS[attack_type]['name'],
            'confidence': confidence,
            'probabilities': probabilities,
            'feature_contributions': contributions,
            'top_features': top_features,
            'explanation_text': explanation_text,
            'detailed_breakdown': detailed_breakdown,
            'attack_description': ATTACK_TYPE_EXPLANATIONS[attack_type]['description']
        }

    def _calculate_contributions(
        self,
        features: Dict[str, float],
        attack_type: str
    ) -> Dict[str, float]:
        """
        Calculate feature contributions (simplified SHAP-like).

        This uses a heuristic approach based on feature ranges and attack type patterns.
        For production, replace with actual SHAP values from the model.
        """
        contributions = {}

        for feature_name, value in features.items():
            if feature_name not in self.feature_descriptions:
                continue

            desc = self.feature_descriptions[feature_name]
            normal_low, normal_high = desc['normal_range']
            high_thresh = desc['high_threshold']
            low_thresh = desc['low_threshold']

            # Calculate deviation from normal range
            if value > high_thresh:
                # Significantly above normal
                deviation = (value - high_thresh) / high_thresh
                contribution = min(1.0, deviation * 0.5)
            elif value < low_thresh:
                # Significantly below normal
                deviation = (low_thresh - value) / low_thresh
                contribution = -min(1.0, deviation * 0.3)
            elif normal_low <= value <= normal_high:
                # Within normal range
                contribution = 0.0
            elif value > normal_high:
                # Slightly above normal
                contribution = 0.2
            else:
                # Slightly below normal
                contribution = -0.1

            # Adjust contribution based on attack type relevance
            attack_info = ATTACK_TYPE_EXPLANATIONS.get(attack_type, {})
            key_indicators = attack_info.get('key_indicators', [])

            if feature_name in key_indicators:
                # This feature is a key indicator for this attack type
                contribution *= 1.5

            contributions[feature_name] = round(contribution, 3)

        return contributions

    def _identify_top_features(
        self,
        contributions: Dict[str, float],
        features: Dict[str, float],
        top_n: int = 3
    ) -> List[Dict[str, Any]]:
        """Identify the top N most influential features"""

        # Sort by absolute contribution
        sorted_features = sorted(
            contributions.items(),
            key=lambda x: abs(x[1]),
            reverse=True
        )[:top_n]

        top_features = []
        for feature_name, contribution in sorted_features:
            desc = self.feature_descriptions.get(feature_name, {})
            value = features.get(feature_name, 0)

            # Determine impact level
            if abs(contribution) > 0.5:
                impact = 'HIGH'
            elif abs(contribution) > 0.2:
                impact = 'MEDIUM'
            else:
                impact = 'LOW'

            top_features.append({
                'name': feature_name,
                'display_name': desc.get('name', feature_name),
                'value': value,
                'unit': desc.get('unit', ''),
                'contribution': contribution,
                'impact': impact,
                'direction': 'increases' if contribution > 0 else 'decreases',
                'description': desc.get('description', '')
            })

        return top_features

    def _generate_explanation_text(
        self,
        attack_type: str,
        top_features: List[Dict],
        confidence: float,
        features: Dict[str, float]
    ) -> str:
        """Generate a natural language explanation"""

        if not top_features:
            return f"Classified as {attack_type} with {confidence*100:.0f}% confidence."

        # Build explanation from top features
        parts = []

        for feature in top_features[:2]:  # Top 2 features
            name = feature['display_name']
            value = feature['value']
            unit = feature['unit']
            direction = feature['direction']
            contribution = feature['contribution']

            if contribution > 0:
                # Positive contribution
                if unit == 'binary':
                    if value == 1:
                        parts.append(f"{name} detected")
                    else:
                        parts.append(f"{name} not detected")
                else:
                    parts.append(f"{name} of {value:.1f}{unit} ({direction} classification)")
            else:
                # Negative contribution
                parts.append(f"Low {name} ({value:.1f}{unit})")

        # Combine into explanation
        if len(parts) >= 2:
            explanation = f"{parts[0]} and {parts[1]}"
        elif parts:
            explanation = parts[0]
        else:
            explanation = f"Pattern matching for {attack_type}"

        # Add confidence context
        if confidence > 0.9:
            confidence_text = "with high confidence"
        elif confidence > 0.7:
            confidence_text = "with moderate confidence"
        else:
            confidence_text = "with low confidence"

        return f"{explanation} {confidence_text} ({confidence*100:.0f}%)."

    def _generate_detailed_breakdown(
        self,
        features: Dict[str, float],
        contributions: Dict[str, float],
        attack_type: str
    ) -> List[Dict[str, Any]]:
        """Generate a detailed feature-by-feature breakdown"""

        breakdown = []

        for feature_name, value in features.items():
            if feature_name not in self.feature_descriptions:
                continue

            desc = self.feature_descriptions[feature_name]
            contribution = contributions.get(feature_name, 0)

            # Determine if value is in normal range
            normal_low, normal_high = desc['normal_range']
            is_normal = normal_low <= value <= normal_high

            # Determine severity
            if abs(contribution) > 0.5:
                severity = 'critical'
            elif abs(contribution) > 0.2:
                severity = 'warning'
            else:
                severity = 'normal'

            breakdown.append({
                'feature': feature_name,
                'display_name': desc['name'],
                'value': value,
                'unit': desc.get('unit', ''),
                'contribution': contribution,
                'is_normal': is_normal,
                'severity': severity,
                'normal_range': f"{normal_low}-{normal_high}",
                'description': desc['description']
            })

        # Sort by absolute contribution (most impactful first)
        breakdown.sort(key=lambda x: abs(x['contribution']), reverse=True)

        return breakdown
