"""
Deep Learning Classifier Service
Provides LSTM time-series classification and Autoencoder anomaly detection
for advanced DDoS detection alongside XGBoost.
"""

import numpy as np
import time
import logging
from typing import Dict, Any, Optional, Tuple, List
from pathlib import Path

logger = logging.getLogger(__name__)

# TensorFlow/Keras imports (lazy-loaded to avoid startup penalty)
tf = None
keras = None

def _load_tf():
    global tf, keras
    if tf is None:
        try:
            import tensorflow as _tf
            tf = _tf
            keras = tf.keras
            logger.info(f"TensorFlow {tf.__version__} loaded successfully")
        except ImportError:
            logger.warning("TensorFlow not available - deep learning features disabled")
            return False
    return True


class LSTMClassifier:
    """
    LSTM-based time-series classifier for DDoS detection.
    
    Instead of classifying individual packets, this model looks at
    sequences of feature vectors over time to detect:
    - Low-and-slow attacks that appear normal individually
    - Gradual escalation patterns
    - Botnet activation sequences
    """
    
    FEATURE_NAMES = [
        'packet_rate', 'avg_packet_size', 'syn_ack_ratio', 'unique_ports',
        'protocol_tcp', 'protocol_udp', 'ip_reputation_score',
        'request_frequency', 'user_agent_entropy'
    ]
    
    SEQUENCE_LENGTH = 10  # Look at last 10 events
    NUM_CLASSES = 4
    
    def __init__(self, model_path: Optional[str] = None):
        self.model_path = model_path
        self.model = None
        self.is_loaded = False
        self.inference_count = 0
        self.total_inference_time = 0
        
    def build_model(self):
        """Build the LSTM model architecture"""
        if not _load_tf():
            return None
        
        model = keras.Sequential([
            keras.layers.LSTM(64, input_shape=(self.SEQUENCE_LENGTH, len(self.FEATURE_NAMES)),
                            return_sequences=True),
            keras.layers.Dropout(0.2),
            keras.layers.LSTM(32),
            keras.layers.Dropout(0.2),
            keras.layers.Dense(16, activation='relu'),
            keras.layers.Dense(self.NUM_CLASSES, activation='softmax')
        ])
        
        model.compile(
            optimizer='adam',
            loss='categorical_crossentropy',
            metrics=['accuracy']
        )
        
        return model
    
    def load(self) -> bool:
        """Load pre-trained model or build a new one"""
        if not _load_tf():
            return False
            
        try:
            if self.model_path and Path(self.model_path).exists():
                self.model = keras.models.load_model(self.model_path)
                logger.info(f"LSTM model loaded from {self.model_path}")
            else:
                # Build untrained model (will use fallback in production)
                self.model = self.build_model()
                logger.info("LSTM model built (untrained - using fallback)")
            
            self.is_loaded = self.model is not None
            return self.is_loaded
            
        except Exception as e:
            logger.error(f"Failed to load LSTM model: {e}")
            self.is_loaded = False
            return False
    
    def predict_sequence(self, feature_sequence: np.ndarray) -> Tuple[str, float, Dict[str, float]]:
        """
        Classify a sequence of feature vectors.
        
        Args:
            feature_sequence: Array of shape (SEQUENCE_LENGTH, 9) containing
                            the last N feature vectors in chronological order
        
        Returns:
            Tuple of (attack_type, confidence, probabilities)
        """
        if not self.is_loaded or self.model is None:
            return self._fallback_predict(feature_sequence)
        
        try:
            start_time = time.time()
            
            # Ensure correct shape: (1, SEQUENCE_LENGTH, 9)
            if feature_sequence.ndim == 2:
                feature_sequence = feature_sequence.reshape(1, *feature_sequence.shape)
            
            # Normalize features (simple min-max scaling)
            feature_sequence = np.clip(feature_sequence, 0, None)
            max_vals = np.array([50000, 2000, 1.0, 200, 1, 1, 1.0, 50000, 4.0])
            feature_sequence = feature_sequence / (max_vals + 1e-8)
            
            # Predict
            probabilities = self.model.predict(feature_sequence, verbose=0)[0]
            prediction = int(np.argmax(probabilities))
            confidence = float(np.max(probabilities))
            
            attack_types = ['udp_flood', 'syn_flood', 'http_flood', 'unknown']
            attack_type = attack_types[prediction]
            
            prob_dict = {
                attack_types[i]: float(probabilities[i])
                for i in range(len(attack_types))
            }
            
            inference_time = (time.time() - start_time) * 1000
            self.inference_count += 1
            self.total_inference_time += inference_time
            
            return attack_type, confidence, prob_dict
            
        except Exception as e:
            logger.error(f"LSTM prediction failed: {e}")
            return self._fallback_predict(feature_sequence)
    
    def _fallback_predict(self, features: np.ndarray) -> Tuple[str, float, Dict[str, float]]:
        """Rule-based fallback when model is unavailable"""
        if features.ndim > 1 and len(features) > 0:
            # Use the most recent feature vector
            latest = features[-1] if len(features) > 0 else features[0]
        else:
            latest = features.flatten() if isinstance(features, np.ndarray) else np.zeros(9)
        
        # Simple heuristic based on packet rate and protocol
        packet_rate = latest[0] if len(latest) > 0 else 0
        syn_ack = latest[2] if len(latest) > 2 else 0
        protocol_udp = latest[5] if len(latest) > 5 else 0
        
        scores = {'udp_flood': 0.0, 'syn_flood': 0.0, 'http_flood': 0.0, 'unknown': 0.5}
        
        if protocol_udp > 0.5 and packet_rate > 1000:
            scores['udp_flood'] = 0.6
        elif syn_ack > 0.6 and packet_rate > 500:
            scores['syn_flood'] = 0.65
        elif packet_rate > 200:
            scores['http_flood'] = 0.55
        
        attack_type = max(scores, key=scores.get)
        return attack_type, scores[attack_type], scores
    
    @property
    def avg_inference_time(self) -> float:
        if self.inference_count == 0:
            return 0.0
        return self.total_inference_time / self.inference_count
    
    def get_stats(self) -> Dict[str, Any]:
        return {
            "model_type": "LSTM",
            "is_loaded": self.is_loaded,
            "sequence_length": self.SEQUENCE_LENGTH,
            "inference_count": self.inference_count,
            "avg_inference_time_ms": round(self.avg_inference_time, 2),
        }


class AutoencoderDetector:
    """
    Autoencoder-based anomaly detector for zero-day DDoS attacks.
    
    Learns what "normal" traffic looks like, then flags anything
    that deviates significantly as an anomaly - even if it's a
    novel attack type never seen before.
    """
    
    FEATURE_NAMES = [
        'packet_rate', 'avg_packet_size', 'syn_ack_ratio', 'unique_ports',
        'protocol_tcp', 'protocol_udp', 'ip_reputation_score',
        'request_frequency', 'user_agent_entropy'
    ]
    
    ANOMALY_THRESHOLD = 0.5  # Reconstruction error threshold
    
    def __init__(self, model_path: Optional[str] = None, threshold: float = 0.5):
        self.model_path = model_path
        self.threshold = threshold
        self.model = None
        self.encoder = None
        self.is_loaded = False
        self.inference_count = 0
        self.total_inference_time = 0
        self.normal_mean = None
        self.normal_std = None
        
    def build_model(self):
        """Build the autoencoder architecture"""
        if not _load_tf():
            return None, None
        
        input_dim = len(self.FEATURE_NAMES)
        
        # Encoder
        encoder_input = keras.layers.Input(shape=(input_dim,))
        x = keras.layers.Dense(16, activation='relu')(encoder_input)
        x = keras.layers.Dense(8, activation='relu')(x)
        bottleneck = keras.layers.Dense(4, activation='relu', name='bottleneck')(x)
        
        # Decoder
        x = keras.layers.Dense(8, activation='relu')(bottleneck)
        x = keras.layers.Dense(16, activation='relu')(x)
        decoder_output = keras.layers.Dense(input_dim, activation='linear')(x)
        
        # Models
        autoencoder = keras.Model(encoder_input, decoder_output, name='autoencoder')
        encoder = keras.Model(encoder_input, bottleneck, name='encoder')
        
        autoencoder.compile(optimizer='adam', loss='mse')
        
        return autoencoder, encoder
    
    def load(self) -> bool:
        """Load pre-trained model or build a new one"""
        if not _load_tf():
            return False
            
        try:
            if self.model_path and Path(self.model_path).exists():
                self.model = keras.models.load_model(self.model_path)
                logger.info(f"Autoencoder model loaded from {self.model_path}")
            else:
                self.model, self.encoder = self.build_model()
                logger.info("Autoencoder model built (untrained - using fallback)")
            
            self.is_loaded = self.model is not None
            return self.is_loaded
            
        except Exception as e:
            logger.error(f"Failed to load autoencoder model: {e}")
            self.is_loaded = False
            return False
    
    def compute_anomaly_score(self, features: np.ndarray) -> float:
        """
        Compute anomaly score based on reconstruction error.
        
        Args:
            features: Single feature vector of shape (9,)
        
        Returns:
            Anomaly score (0=normal, 1=highly anomalous)
        """
        if not self.is_loaded or self.model is None:
            return self._fallback_anomaly_score(features)
        
        try:
            start_time = time.time()
            
            # Reshape for batch prediction
            if features.ndim == 1:
                features = features.reshape(1, -1)
            
            # Normalize
            features = np.clip(features, 0, None)
            max_vals = np.array([50000, 2000, 1.0, 200, 1, 1, 1.0, 50000, 4.0])
            features_norm = features / (max_vals + 1e-8)
            
            # Reconstruct
            reconstruction = self.model.predict(features_norm, verbose=0)
            
            # Compute MSE
            mse = np.mean((features_norm - reconstruction) ** 2)
            
            # Normalize to 0-1 range (using sigmoid-like mapping)
            score = float(min(1.0, mse * 10))  # Scale factor
            
            inference_time = (time.time() - start_time) * 1000
            self.inference_count += 1
            self.total_inference_time += inference_time
            
            return score
            
        except Exception as e:
            logger.error(f"Autoencoder prediction failed: {e}")
            return self._fallback_anomaly_score(features)
    
    def _fallback_anomaly_score(self, features: np.ndarray) -> float:
        """Rule-based fallback anomaly scoring"""
        if isinstance(features, np.ndarray):
            flat = features.flatten()
        else:
            flat = np.zeros(9)
        
        # Check for extreme values
        packet_rate = flat[0] if len(flat) > 0 else 0
        syn_ack = flat[2] if len(flat) > 2 else 0
        reputation = flat[6] if len(flat) > 6 else 0.5
        
        score = 0.0
        if packet_rate > 30000:
            score += 0.3
        if syn_ack > 0.9:
            score += 0.3
        if reputation < 0.2:
            score += 0.2
        
        return min(1.0, score)
    
    def is_anomalous(self, features: np.ndarray) -> bool:
        """Check if the input is anomalous"""
        score = self.compute_anomaly_score(features)
        return score > self.threshold
    
    @property
    def avg_inference_time(self) -> float:
        if self.inference_count == 0:
            return 0.0
        return self.total_inference_time / self.inference_count
    
    def get_stats(self) -> Dict[str, Any]:
        return {
            "model_type": "Autoencoder",
            "is_loaded": self.is_loaded,
            "anomaly_threshold": self.threshold,
            "inference_count": self.inference_count,
            "avg_inference_time_ms": round(self.avg_inference_time, 2),
        }


class DeepLearningClassifier:
    """
    Unified interface for deep learning models.
    Manages both LSTM and Autoencoder.
    """
    
    def __init__(
        self,
        lstm_model_path: Optional[str] = None,
        autoencoder_model_path: Optional[str] = None,
        anomaly_threshold: float = 0.5,
    ):
        self.lstm = LSTMClassifier(model_path=lstm_model_path)
        self.autoencoder = AutoencoderDetector(
            model_path=autoencoder_model_path,
            threshold=anomaly_threshold
        )
    
    async def initialize(self):
        """Load both models"""
        self.lstm.load()
        self.autoencoder.load()
        logger.info("Deep Learning Classifier initialized")
    
    def classify(self, features: Dict[str, Any], feature_sequence: Optional[np.ndarray] = None) -> Dict[str, Any]:
        """
        Classify using both models and return combined results.
        
        Args:
            features: Current feature dictionary
            feature_sequence: Optional sequence of past features for LSTM
        
        Returns:
            Combined classification results
        """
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
        ])
        
        result = {
            "lstm": None,
            "autoencoder": None,
            "ensemble_prediction": None,
        }
        
        # LSTM prediction (if sequence available)
        if feature_sequence is not None and self.lstm.is_loaded:
            lstm_type, lstm_conf, lstm_probs = self.lstm.predict_sequence(feature_sequence)
            result["lstm"] = {
                "prediction": lstm_type,
                "confidence": lstm_conf,
                "probabilities": lstm_probs,
            }
        
        # Autoencoder anomaly score
        anomaly_score = self.autoencoder.compute_anomaly_score(feature_vector)
        result["autoencoder"] = {
            "anomaly_score": anomaly_score,
            "is_anomalous": anomaly_score > self.autoencoder.threshold,
            "threshold": self.autoencoder.threshold,
        }
        
        # Ensemble: if autoencoder says anomalous and LSTM has low confidence,
        # lean toward "unknown" (possible zero-day)
        if result["autoencoder"]["is_anomalous"]:
            if result["lstm"] and result["lstm"]["confidence"] < 0.6:
                result["ensemble_prediction"] = {
                    "type": "unknown",
                    "confidence": anomaly_score,
                    "reason": "Anomalous pattern detected - possible zero-day attack"
                }
            elif result["lstm"]:
                result["ensemble_prediction"] = {
                    "type": result["lstm"]["prediction"],
                    "confidence": result["lstm"]["confidence"] * 0.8,  # Discount confidence
                    "reason": "LSTM prediction with anomaly flag"
                }
        
        return result
    
    def get_stats(self) -> Dict[str, Any]:
        return {
            "lstm": self.lstm.get_stats(),
            "autoencoder": self.autoencoder.get_stats(),
        }
