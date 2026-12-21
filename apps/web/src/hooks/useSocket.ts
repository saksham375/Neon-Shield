'use client';

import { useEffect, useState, useCallback } from 'react';
import { io, Socket } from 'socket.io-client';
import { useAttackStore, Attack } from '@/store/useAttackStore';

const SOCKET_URL = process.env.NEXT_PUBLIC_SOCKET_URL || 'http://localhost:8000';

// Map backend attack format to frontend Attack interface
function mapAttackData(raw: any): Attack {
  const volume = raw.volume_rps || raw.volume || 100;
  return {
    id: raw.id || `attack-${Date.now()}`,
    timestamp: raw.timestamp || new Date().toISOString(),
    source: {
      lat: raw.source_lat ?? raw.source?.lat ?? 0,
      lng: raw.source_lng ?? raw.source?.lng ?? 0,
      country: raw.source_country || raw.source?.country || 'Unknown',
      city: raw.source_city || raw.source?.city,
      isp: raw.source_isp || raw.source?.isp,
      ip: raw.source_ip || raw.source?.ip,
      ipHash: raw.source_ip_hash,
      asn: raw.metadata?.source_asn,
    },
    target: {
      lat: raw.target_lat ?? raw.target?.lat ?? 0,
      lng: raw.target_lng ?? raw.target?.lng ?? 0,
      country: raw.target_country || raw.target?.country || 'Unknown',
      city: raw.target_city || raw.target?.city,
      ip: raw.target_ip || raw.target?.ip,
      ipHash: raw.target_ip_hash,
    },
    type: raw.attack_type || raw.type || 'unknown',
    confidence: raw.confidence || 0.5,
    volume,
    ppsHistory: [volume],
    protocol: raw.protocol,
    packetSize: raw.packet_size,
    
    // Explainability fields (NEW)
    probabilities: raw.probabilities,
    featureContributions: raw.feature_contributions,
    topFeatures: raw.top_features,
    explanationText: raw.explanation_text,
    thresholdUsed: raw.threshold_used,
    
    metadata: raw.metadata,
  };
}

export function useSocket() {
  const [isConnected, setIsConnected] = useState(false);
  const [socket, setSocket] = useState<Socket | null>(null);
  const addAttack = useAttackStore((state) => state.addAttack);
  const updateStats = useAttackStore((state) => state.updateStats);

  useEffect(() => {
    const socketInstance = io(SOCKET_URL, {
      transports: ['websocket', 'polling'],
      reconnection: true,
      reconnectionAttempts: Infinity,
      reconnectionDelay: 1000,
      reconnectionDelayMax: 5000,
      timeout: 10000,
    });

    socketInstance.on('connect', () => {
      console.log('🔗 Neon-Shield connected');
      setIsConnected(true);
    });

    socketInstance.on('disconnect', (reason) => {
      console.log('❌ Disconnected from Neon-Shield:', reason);
      setIsConnected(false);
    });

    socketInstance.on('connect_error', (error) => {
      console.error('Connection error:', error);
      setIsConnected(false);
    });

    // Listen for attack events
    socketInstance.on('attack', (data: any) => {
      // Validate data before mapping
      if (!data || (!data.source && !data.source_lat) || (!data.target && !data.target_lat)) {
        console.warn('Received malformed attack data:', data);
        return;
      }
      const mappedAttack = mapAttackData(data);
      addAttack(mappedAttack);
    });

    // Listen for stats updates
    socketInstance.on('stats', (data: any) => {
      updateStats(data);
    });

    // Listen for connected confirmation
    socketInstance.on('connected', (data: any) => {
      console.log('📡 Server message:', data);
    });

    setSocket(socketInstance);

    return () => {
      socketInstance.disconnect();
    };
  }, [addAttack, updateStats]);

  const emitAttack = useCallback(
    (attack: Attack) => {
      if (socket && isConnected) {
        socket.emit('attack', attack);
      }
    },
    [socket, isConnected]
  );

  return { isConnected, socket, emitAttack };
}
