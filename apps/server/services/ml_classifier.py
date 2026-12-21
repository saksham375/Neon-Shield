import pickle
import numpy as np
from typing import Dict, Any, Optional, Tuple
from pathlib import Path
import logging

logger = logging.getLogger(__name__)


class MLClassifier:
    def __init__(self, model_path: str, confidence_threshold: float = 0.7):
        self.model_path = model_path
        self.confidence_threshold = confidence_threshold
        self.model = None
        self.feature_names = [
            'packet_rate',
            'avg_packet_size',
            'syn_ack_ratio',
            'unique_ports',
            'protocol_tcp',
            'protocol_udp',
            'ip_reputation_score',
            'request_frequency',
            'user_agent_entropy'
        ]

    async def load_model(self):
        """Load the ML model from disk"""
        try:
            model_file = Path(self.model_path)
            if model_file.exists():
                with open(model_file, 'rb') as f:
                    self.model = pickle.load(f)
                logger.info(f"ML model loaded from {self.model_path}")
            else:
                logger.warning(f"Model file not found: {self.model_path}")
                self.model = None
        except Exception as e:
            logger.error(f"Failed to load ML model: {e}")
            self.model = None

    async def classify(self, features: Dict[str, Any]) -> Tuple[str, float]:
        """
        Classify attack type and confidence score

        Args:
            features: Dictionary of network features

        Returns:
            Tuple of (attack_type, confidence_score)
        """
        if self.model is None:
            # Fallback to rule-based classification
            return self._rule_based_classify(features)

        try:
            # Extract features in correct order
            feature_vector = np.array([
                features.get('packet_rate', 0),
                features.get('avg_packet_size', 0),
                features.get('syn_ack_ratio', 0),
                features.get('unique_ports', 0),
                1 if features.get('protocol') == 'TCP' else 0,
                1 if features.get('protocol') == 'UDP' else 0,
                features.get('ip_reputation_score', 0),
                features.get('request_frequency', 0),
                features.get('user_agent_entropy', 0)
            ]).reshape(1, -1)

            # Get prediction and probability
            prediction = self.model.predict(feature_vector)[0]
            probabilities = self.model.predict_proba(feature_vector)[0]
            confidence = float(np.max(probabilities))

            # Map prediction to attack type
            attack_type_map = {
                0: 'udp_flood',
                1: 'syn_flood',
                2: 'http_flood',
                3: 'unknown'
            }

            attack_type = attack_type_map.get(prediction, 'unknown')

            logger.debug(f"ML Classification: {attack_type} (confidence: {confidence:.2f})")
            return attack_type, confidence

        except Exception as e:
            logger.error(f"ML classification failed: {e}")
            return self._rule_based_classify(features)

    def _rule_based_classify(self, features: Dict[str, Any]) -> Tuple[str, float]:
        """
        Fallback rule-based classification when ML model is unavailable
        """
        packet_rate = features.get('packet_rate', 0)
        syn_ack_ratio = features.get('syn_ack_ratio', 0)
        unique_ports = features.get('unique_ports', 0)
        protocol = features.get('protocol', 'TCP')

        # Simple heuristics
        if protocol == 'UDP' and packet_rate > 1000:
            return 'udp_flood', 0.6

        if syn_ack_ratio > 0.8 and packet_rate > 500:
            return 'syn_flood', 0.65

        if features.get('request_frequency', 0) > 100:
            return 'http_flood', 0.55

        return 'unknown', 0.3

    async def save_model(self, model, path: Optional[str] = None):
        """Save model to disk"""
        save_path = path or self.model_path
        try:
            Path(save_path).parent.mkdir(parents=True, exist_ok=True)
            with open(save_path, 'wb') as f:
                pickle.dump(model, f)
            logger.info(f"Model saved to {save_path}")
        except Exception as e:
            logger.error(f"Failed to save model: {e}")
            raise


class FallbackPredictor:
    """
    Rule-based fallback predictor when ML model is unavailable
    """

    def predict(self, features: Dict[str, Any]) -> Tuple[str, float, Dict[str, float]]:
        """Rule-based prediction"""
        packet_rate = features.get('packet_rate', 0)
        syn_ack_ratio = features.get('syn_ack_ratio', 0)
        unique_ports = features.get('unique_ports', 0)
        protocol_tcp = features.get('protocol_tcp', 0)
        protocol_udp = features.get('protocol_udp', 0)
        request_frequency = features.get('request_frequency', 0)

        scores = {
            'udp_flood': 0.0,
            'syn_flood': 0.0,
            'http_flood': 0.0,
            'unknown': 0.0
        }

        # UDP Flood detection
        if protocol_udp and packet_rate > 500:
            scores['udp_flood'] = min(0.9, 0.5 + (packet_rate / 5000))

        # SYN Flood detection
        if syn_ack_ratio > 0.6 and packet_rate > 300:
            scores['syn_flood'] = min(0.9, 0.5 + (syn_ack_ratio * 0.4))

        # HTTP Flood detection
        if request_frequency > 100 and protocol_tcp:
            scores['http_flood'] = min(0.85, 0.5 + (request_frequency / 1000))

        # If no strong signal, mark as unknown
        max_score = max(scores.values())
        if max_score < 0.5:
            scores['unknown'] = 0.6
            return 'unknown', 0.6, scores

        # Return highest scoring type
        attack_type = max(scores, key=scores.get)
        confidence = scores[attack_type]

        return attack_type, confidence, scores
