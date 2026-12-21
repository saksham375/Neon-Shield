"""
Sequence Buffer Service
Maintains rolling windows of feature vectors for LSTM temporal classification.
"""

import time
import logging
from typing import Dict, List, Optional, Tuple
from collections import defaultdict
import numpy as np

logger = logging.getLogger(__name__)


class SequenceBuffer:
    """
    Maintains a rolling window of feature vectors per source IP.
    
    When the buffer reaches the required length (SEQUENCE_LENGTH),
    it can be fed to the LSTM classifier for temporal analysis.
    
    This enables detection of:
    - Gradual attack escalation
    - Low-and-slow attacks
    - Botnet activation patterns
    """
    
    SEQUENCE_LENGTH = 10
    TTL_SECONDS = 300  # 5 minutes
    MAX_ENTRIES = 1000  # Max source IPs to track
    
    def __init__(self, sequence_length: int = 10, ttl_seconds: int = 300):
        self.sequence_length = sequence_length
        self.ttl_seconds = ttl_seconds
        
        # Buffer: source_ip -> list of (timestamp, feature_vector)
        self._buffers: Dict[str, List[Tuple[float, np.ndarray]]] = defaultdict(list)
        self._last_cleanup = time.time()
    
    def add(self, source_ip: str, features: Dict[str, float]) -> Optional[np.ndarray]:
        """
        Add a feature vector to the buffer for a source IP.
        
        Args:
            source_ip: Source IP address (or hash) to track
            features: Feature dictionary from the attack
        
        Returns:
            Complete sequence if buffer is ready, None otherwise
        """
        now = time.time()
        
        # Convert features to numpy array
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
        
        # Add to buffer
        self._buffers[source_ip].append((now, feature_vector))
        
        # Trim old entries
        self._trim_buffer(source_ip, now)
        
        # Periodic cleanup of stale IPs
        if now - self._last_cleanup > 60:
            self._cleanup_stale()
            self._last_cleanup = now
        
        # Return sequence if ready
        if len(self._buffers[source_ip]) >= self.sequence_length:
            return self.get_sequence(source_ip)
        
        return None
    
    def get_sequence(self, source_ip: str) -> Optional[np.ndarray]:
        """
        Get the complete feature sequence for a source IP.
        
        Returns:
            Array of shape (SEQUENCE_LENGTH, 9) or None if not ready
        """
        buffer = self._buffers.get(source_ip, [])
        
        if len(buffer) < self.sequence_length:
            return None
        
        # Take the last SEQUENCE_LENGTH entries
        recent = buffer[-self.sequence_length:]
        
        # Stack feature vectors
        sequence = np.stack([f for _, f in recent])
        
        return sequence
    
    def get_buffer_size(self, source_ip: str) -> int:
        """Get current buffer size for a source IP"""
        return len(self._buffers.get(source_ip, []))
    
    def get_stats(self) -> Dict:
        """Get buffer statistics"""
        total_entries = sum(len(buf) for buf in self._buffers.values())
        return {
            "tracked_ips": len(self._buffers),
            "total_entries": total_entries,
            "sequence_length": self.sequence_length,
            "ttl_seconds": self.ttl_seconds,
            "max_entries": self.MAX_ENTRIES,
        }
    
    def _trim_buffer(self, source_ip: str, now: float):
        """Remove old entries from a source IP's buffer"""
        if source_ip not in self._buffers:
            return
        
        # Remove entries older than TTL
        self._buffers[source_ip] = [
            (ts, fv) for ts, fv in self._buffers[source_ip]
            if now - ts < self.ttl_seconds
        ]
        
        # Also limit buffer size
        if len(self._buffers[source_ip]) > self.sequence_length * 2:
            self._buffers[source_ip] = self._buffers[source_ip][-self.sequence_length * 2:]
    
    def _cleanup_stale(self):
        """Remove stale IPs that haven't been updated recently"""
        now = time.time()
        stale_ips = [
            ip for ip, buf in self._buffers.items()
            if buf and now - buf[-1][0] > self.ttl_seconds
        ]
        
        for ip in stale_ips:
            del self._buffers[ip]
        
        # If still too many entries, remove oldest
        if len(self._buffers) > self.MAX_ENTRIES:
            # Sort by last update time
            sorted_ips = sorted(
                self._buffers.keys(),
                key=lambda ip: self._buffers[ip][-1][0] if self._buffers[ip] else 0
            )
            # Remove oldest
            for ip in sorted_ips[:len(sorted_ips) - self.MAX_ENTRIES]:
                del self._buffers[ip]
        
        if stale_ips:
            logger.debug(f"Cleaned up {len(stale_ips)} stale IP buffers")
    
    def clear(self):
        """Clear all buffers"""
        self._buffers.clear()
