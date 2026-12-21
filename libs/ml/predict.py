"""
Neon-Shield ML Inference Script
Real-time prediction for DDoS attack classification
"""

import pickle
import numpy as np
from typing import Dict, Any, Tuple, Optional
from pathlib import Path
import logging
import time

logger = logging.getLogger(__name__)


class AttackPredictor:
    def __init__(self, model_path: str, scaler_path: Optional[str] = None):
        self.model_path = model_path
        self.scaler_path = scaler_path
        self.model = None
        self.scaler = None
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
        self.attack_types = ['udp_flood', 'syn_flood', 'http_flood', 'unknown']

    def load(self) -> bool:
        """Load model and scaler from disk"""
        try:
            # Load model
            with open(self.model_path, 'rb') as f:
                self.model = pickle.load(f)
            logger.info(f"Model loaded from {self.model_path}")

            # Load scaler if provided
            if self.scaler_path and Path(self.scaler_path).exists():
                with open(self.scaler_path, 'rb') as f:
                    self.scaler = pickle.load(f)
                logger.info(f"Scaler loaded from {self.scaler_path}")

            return True

        except Exception as e:
            logger.error(f"Failed to load model: {e}")
            return False

    def predict(self, features: Dict[str, Any]) -> Tuple[str, float, Dict[str, float]]:
        """
        Predict attack type from features

        Args:
            features: Dictionary of network features

        Returns:
            Tuple of (attack_type, confidence, all_probabilities)
        """
        if self.model is None:
            raise RuntimeError("Model not loaded. Call load() first.")

        start_time = time.time()

        try:
            # Extract features in correct order
            feature_vector = np.array([
                features.get('packet_rate', 0),
                features.get('avg_packet_size', 0),
                features.get('syn_ack_ratio', 0),
                features.get('unique_ports', 0),
                features.get('protocol_tcp', 0),
                features.get('protocol_udp', 0),
                features.get('ip_reputation_score', 0),
                features.get('request_frequency', 0),
                features.get('user_agent_entropy', 0)
            ]).reshape(1, -1)

            # Scale features if scaler is available
            if self.scaler:
                feature_vector = self.scaler.transform(feature_vector)

            # Get prediction and probabilities
            prediction = self.model.predict(feature_vector)[0]
            probabilities = self.model.predict_proba(feature_vector)[0]

            # Map to attack type
            attack_type = self.attack_types[prediction]
            confidence = float(np.max(probabilities))

            # Create probability dict
            prob_dict = {
                self.attack_types[i]: float(probabilities[i])
                for i in range(len(self.attack_types))
            }

            inference_time = (time.time() - start_time) * 1000  # ms
            logger.debug(f"Inference completed in {inference_time:.2f}ms")

            return attack_type, confidence, prob_dict

        except Exception as e:
            logger.error(f"Prediction failed: {e}")
            return 'unknown', 0.0, {'unknown': 1.0}

    def explain_prediction(self, features: Dict[str, Any]) -> Dict[str, Any]:
        """
        Get feature importance for explanation
        """
        if self.model is None:
            return {}

        try:
            # Get feature importances from model
            importances = self.model.feature_importances_

            # Create explanation dict
            explanation = {
                'feature_importance': {
                    name: float(imp)
                    for name, imp in zip(self.feature_names, importances)
                },
                'input_features': features
            }

            return explanation

        except Exception as e:
            logger.error(f"Explanation failed: {e}")
            return {}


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
