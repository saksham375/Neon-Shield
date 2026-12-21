"""
Model Manager Service
Handles model loading, shadow deployment, and A/B testing
"""

import pickle
import numpy as np
from typing import Dict, Any, Optional, Tuple, List
from pathlib import Path
from datetime import datetime, timedelta
import logging
import json
import time

logger = logging.getLogger(__name__)


class ModelVersion:
    """Represents a versioned ML model"""

    def __init__(
        self,
        version: str,
        model_path: str,
        scaler_path: Optional[str] = None,
        metadata: Optional[Dict] = None
    ):
        self.version = version
        self.model_path = model_path
        self.scaler_path = scaler_path
        self.metadata = metadata or {}
        self.model = None
        self.scaler = None
        self.loaded_at = None
        self.predictions_count = 0
        self.correct_predictions = 0

    def load(self) -> bool:
        """Load model from disk"""
        try:
            with open(self.model_path, "rb") as f:
                self.model = pickle.load(f)

            if self.scaler_path and Path(self.scaler_path).exists():
                with open(self.scaler_path, "rb") as f:
                    self.scaler = pickle.load(f)

            self.loaded_at = datetime.utcnow()
            logger.info(f"Loaded model version {self.version}")
            return True

        except Exception as e:
            logger.error(f"Failed to load model {self.version}: {e}")
            return False

    def predict(self, features: np.ndarray) -> Tuple[int, float, Dict[str, float]]:
        """Make prediction with this model"""
        if self.model is None:
            raise RuntimeError(f"Model {self.version} not loaded")

        start_time = time.time()

        # Scale features if scaler available
        if self.scaler:
            features = self.scaler.transform(features)

        # Get prediction
        prediction = self.model.predict(features)[0]
        probabilities = self.model.predict_proba(features)[0]

        attack_types = ["udp_flood", "syn_flood", "http_flood", "unknown"]
        confidence = float(np.max(probabilities))
        prob_dict = {
            attack_types[i]: float(probabilities[i])
            for i in range(len(attack_types))
        }

        self.predictions_count += 1
        inference_time = (time.time() - start_time) * 1000

        return prediction, confidence, prob_dict

    def record_outcome(self, correct: bool):
        """Record whether a prediction was correct"""
        if correct:
            self.correct_predictions += 1

    @property
    def accuracy(self) -> float:
        """Calculate accuracy from recorded outcomes"""
        if self.predictions_count == 0:
            return 0.0
        return self.correct_predictions / self.predictions_count

    def get_stats(self) -> Dict[str, Any]:
        """Get model statistics"""
        return {
            "version": self.version,
            "loaded_at": self.loaded_at.isoformat() if self.loaded_at else None,
            "predictions_count": self.predictions_count,
            "correct_predictions": self.correct_predictions,
            "accuracy": self.accuracy,
            "model_path": self.model_path
        }


class ModelManager:
    """
    Manages production and shadow models for A/B testing

    Features:
    - Load production model
    - Load shadow model (new candidate)
    - Compare predictions in real-time
    - Auto-promote shadow to production if better
    """

    FEATURE_NAMES = [
        "packet_rate", "avg_packet_size", "syn_ack_ratio", "unique_ports",
        "protocol_tcp", "protocol_udp", "ip_reputation_score",
        "request_frequency", "user_agent_entropy"
    ]

    def __init__(
        self,
        production_model_path: str,
        shadow_model_path: Optional[str] = None,
        auto_promote: bool = True,
        comparison_window_hours: int = 24,
        promote_threshold: float = 0.02
    ):
        self.production_model_path = production_model_path
        self.shadow_model_path = shadow_model_path
        self.production_model: Optional[ModelVersion] = None
        self.shadow_model: Optional[ModelVersion] = None
        self.auto_promote = auto_promote
        self.comparison_window = timedelta(hours=comparison_window_hours)
        self.promote_threshold = promote_threshold
        self.promotion_history: List[Dict] = []
        self.prediction_log: List[Dict] = []

    async def initialize(self):
        """Load models"""
        # Load production model
        if Path(self.production_model_path).exists():
            self.production_model = ModelVersion(
                version="production",
                model_path=self.production_model_path,
                scaler_path=str(Path(self.production_model_path).parent / "scaler.pkl")
            )
            self.production_model.load()

        # Load shadow model if provided
        if self.shadow_model_path and Path(self.shadow_model_path).exists():
            self.shadow_model = ModelVersion(
                version="shadow",
                model_path=self.shadow_model_path,
                scaler_path=str(Path(self.shadow_model_path).parent / "scaler.pkl")
            )
            self.shadow_model.load()

        logger.info("Model manager initialized")

    def predict(self, features: Dict[str, Any]) -> Dict[str, Any]:
        """
        Make prediction using production model (and shadow if available)

        Returns prediction with metadata for logging
        """
        # Convert features dict to numpy array
        feature_vector = np.array([
            features.get("packet_rate", 0),
            features.get("avg_packet_size", 0),
            features.get("syn_ack_ratio", 0),
            features.get("unique_ports", 0),
            features.get("protocol_tcp", 0),
            features.get("protocol_udp", 0),
            features.get("ip_reputation_score", 0),
            features.get("request_frequency", 0),
            features.get("user_agent_entropy", 0)
        ]).reshape(1, -1)

        result = {
            "timestamp": datetime.utcnow().isoformat(),
            "features": features,
            "production": None,
            "shadow": None,
            "promoted": False
        }

        # Production prediction
        if self.production_model:
            try:
                pred, conf, probs = self.production_model.predict(feature_vector)
                attack_types = ["udp_flood", "syn_flood", "http_flood", "unknown"]
                result["production"] = {
                    "prediction": attack_types[pred],
                    "confidence": conf,
                    "probabilities": probs
                }
            except Exception as e:
                logger.error(f"Production prediction failed: {e}")

        # Shadow prediction (for comparison only)
        if self.shadow_model:
            try:
                pred, conf, probs = self.shadow_model.predict(feature_vector)
                attack_types = ["udp_flood", "syn_flood", "http_flood", "unknown"]
                result["shadow"] = {
                    "prediction": attack_types[pred],
                    "confidence": conf,
                    "probabilities": probs
                }
            except Exception as e:
                logger.error(f"Shadow prediction failed: {e}")

        # Log prediction
        self.prediction_log.append(result)

        # Check for promotion
        if self.auto_promote and self.shadow_model:
            promotion_needed = self._check_promotion_needed()
            if promotion_needed:
                self._promote_shadow()
                result["promoted"] = True

        return result

    def _check_promotion_needed(self) -> bool:
        """Check if shadow model should be promoted"""
        if not self.production_model or not self.shadow_model:
            return False

        # Need enough predictions to compare
        if self.production_model.predictions_count < 100:
            return False
        if self.shadow_model.predictions_count < 100:
            return False

        # Check if shadow is significantly better
        shadow_acc = self.shadow_model.accuracy
        prod_acc = self.production_model.accuracy

        improvement = shadow_acc - prod_acc
        if improvement >= self.promote_threshold:
            logger.info(f"Shadow model improvement: {improvement:.4f} >= {self.promote_threshold}")
            return True

        return False

    def _promote_shadow(self):
        """Promote shadow model to production"""
        if not self.shadow_model:
            return

        # Record promotion
        promotion = {
            "timestamp": datetime.utcnow().isoformat(),
            "from_version": self.production_model.version if self.production_model else "none",
            "to_version": self.shadow_model.version,
            "shadow_accuracy": self.shadow_model.accuracy,
            "production_accuracy": self.production_model.accuracy if self.production_model else 0
        }
        self.promotion_history.append(promotion)

        # Swap models
        old_production = self.production_model
        self.production_model = self.shadow_model
        self.shadow_model = None

        logger.info(f"Model promoted: {promotion}")

    def set_shadow_model(self, model_path: str, version: str = "shadow"):
        """Set a new shadow model for A/B testing"""
        self.shadow_model = ModelVersion(
            version=version,
            model_path=model_path,
            scaler_path=str(Path(model_path).parent / "scaler.pkl")
        )
        self.shadow_model.load()
        logger.info(f"Shadow model set: {version}")

    def get_model_status(self) -> Dict[str, Any]:
        """Get current model status"""
        return {
            "production": self.production_model.get_stats() if self.production_model else None,
            "shadow": self.shadow_model.get_stats() if self.shadow_model else None,
            "promotion_history": self.promotion_history[-5:],  # Last 5 promotions
            "total_predictions_logged": len(self.prediction_log),
            "auto_promote_enabled": self.auto_promote,
            "promote_threshold": self.promote_threshold
        }

    def get_prediction_comparison(self, last_n: int = 100) -> List[Dict]:
        """Get recent predictions for comparison"""
        return self.prediction_log[-last_n:]


class FallbackPredictor:
    """
    Rule-based fallback predictor when ML model is unavailable
    """

    def predict(self, features: Dict[str, Any]) -> Tuple[str, float, Dict[str, float]]:
        """Rule-based prediction"""
        packet_rate = features.get("packet_rate", 0)
        syn_ack_ratio = features.get("syn_ack_ratio", 0)
        protocol_tcp = features.get("protocol_tcp", 0)
        protocol_udp = features.get("protocol_udp", 0)
        request_frequency = features.get("request_frequency", 0)

        scores = {
            "udp_flood": 0.0,
            "syn_flood": 0.0,
            "http_flood": 0.0,
            "unknown": 0.0
        }

        # UDP Flood detection
        if protocol_udp and packet_rate > 500:
            scores["udp_flood"] = min(0.9, 0.5 + (packet_rate / 5000))

        # SYN Flood detection
        if syn_ack_ratio > 0.6 and packet_rate > 300:
            scores["syn_flood"] = min(0.9, 0.5 + (syn_ack_ratio * 0.4))

        # HTTP Flood detection
        if request_frequency > 100 and protocol_tcp:
            scores["http_flood"] = min(0.85, 0.5 + (request_frequency / 1000))

        # If no strong signal, mark as unknown
        max_score = max(scores.values())
        if max_score < 0.5:
            scores["unknown"] = 0.6
            return "unknown", 0.6, scores

        # Return highest scoring type
        attack_type = max(scores, key=scores.get)
        confidence = scores[attack_type]

        return attack_type, confidence, scores
