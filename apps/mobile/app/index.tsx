import { useEffect, useState, useRef } from 'react';
import { View, Text, StyleSheet, ScrollView, TouchableOpacity, Dimensions, Alert } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import io from 'socket.io-client';
import { getPushNotificationService } from '../services/PushNotificationService';

const SOCKET_URL = 'http://localhost:8000';
const { width } = Dimensions.get('window');

interface Attack {
  id: string;
  timestamp: string;
  source: { lat: number; lng: number; country: string };
  target: { lat: number; lng: number; country: string };
  type: 'udp_flood' | 'syn_flood' | 'http_flood' | 'unknown';
  confidence: number;
  volume: number;
}

export default function Home() {
  const [isConnected, setIsConnected] = useState(false);
  const [attacks, setAttacks] = useState<Attack[]>([]);
  const [stats, setStats] = useState({
    total: 0,
    udp: 0,
    syn: 0,
    http: 0,
  });
  const [pushToken, setPushToken] = useState<string | null>(null);
  const notificationService = useRef(getPushNotificationService());

  useEffect(() => {
    // Initialize push notifications
    const initNotifications = async () => {
      const token = await notificationService.current.initialize();
      setPushToken(token);
      if (token) {
        console.log('Push token:', token);
      }
    };

    initNotifications();

    const socket = io(SOCKET_URL, {
      transports: ['websocket'],
      reconnection: true,
    });

    socket.on('connect', () => {
      setIsConnected(true);
    });

    socket.on('disconnect', () => {
      setIsConnected(false);
    });

    socket.on('attack', (data: Attack) => {
      setAttacks((prev) => [...prev.slice(-49), data]);
      setStats((prev) => ({
        total: prev.total + 1,
        udp: data.type === 'udp_flood' ? prev.udp + 1 : prev.udp,
        syn: data.type === 'syn_flood' ? prev.syn + 1 : prev.syn,
        http: data.type === 'http_flood' ? prev.http + 1 : prev.http,
      }));

      // Send push notification for high confidence attacks
      if (data.confidence > 0.8) {
        notificationService.current.sendAttackAlert({
          type: data.type,
          sourceCountry: data.source.country,
          targetCountry: data.target.country,
          confidence: data.confidence,
          packetsPerSecond: data.volume,
        });
      }
    });

    return () => {
      socket.disconnect();
    };
  }, []);

  const getTypeColor = (type: string) => {
    switch (type) {
      case 'udp_flood':
        return '#ffcc00';
      case 'syn_flood':
        return '#ff8800';
      case 'http_flood':
        return '#ff0055';
      default:
        return '#00f2ff';
    }
  };

  return (
    <SafeAreaView style={styles.container}>
      {/* Header */}
      <View style={styles.header}>
        <View style={styles.headerLeft}>
          <Text style={styles.logo}>🛡️ NEON-SHIELD</Text>
          <Text style={styles.subtitle}>Mobile Companion</Text>
        </View>
        <View style={styles.statusContainer}>
          <View
            style={[styles.statusDot, { backgroundColor: isConnected ? '#00ff88' : '#ff0055' }]}
          />
          <Text style={styles.statusText}>{isConnected ? 'LIVE' : 'OFFLINE'}</Text>
        </View>
      </View>

      {/* Stats Grid */}
      <View style={styles.statsGrid}>
        <View style={[styles.statBox, { borderColor: '#00f2ff' }]}>
          <Text style={[styles.statValue, { color: '#00f2ff' }]}>{stats.total}</Text>
          <Text style={styles.statLabel}>TOTAL</Text>
        </View>
        <View style={[styles.statBox, { borderColor: '#ffcc00' }]}>
          <Text style={[styles.statValue, { color: '#ffcc00' }]}>{stats.udp}</Text>
          <Text style={styles.statLabel}>UDP</Text>
        </View>
        <View style={[styles.statBox, { borderColor: '#ff8800' }]}>
          <Text style={[styles.statValue, { color: '#ff8800' }]}>{stats.syn}</Text>
          <Text style={styles.statLabel}>SYN</Text>
        </View>
        <View style={[styles.statBox, { borderColor: '#ff0055' }]}>
          <Text style={[styles.statValue, { color: '#ff0055' }]}>{stats.http}</Text>
          <Text style={styles.statLabel}>HTTP</Text>
        </View>
      </View>

      {/* Attack Feed */}
      <View style={styles.feedContainer}>
        <Text style={styles.feedTitle}>LIVE ATTACK FEED</Text>
        <ScrollView style={styles.feedScroll}>
          {attacks.length === 0 ? (
            <View style={styles.emptyState}>
              <Text style={styles.emptyText}>Waiting for attack data...</Text>
            </View>
          ) : (
            attacks
              .slice()
              .reverse()
              .map((attack, index) => (
                <View key={attack.id || index} style={styles.attackItem}>
                  <View style={styles.attackHeader}>
                    <View
                      style={[
                        styles.typeBadge,
                        { backgroundColor: getTypeColor(attack.type) + '20' },
                      ]}
                    >
                      <Text style={[styles.typeText, { color: getTypeColor(attack.type) }]}>
                        {attack.type.replace('_', ' ').toUpperCase()}
                      </Text>
                    </View>
                    <Text style={styles.confidence}>
                      {(attack.confidence * 100).toFixed(0)}%
                    </Text>
                  </View>
                  <View style={styles.attackRoute}>
                    <Text style={styles.routeText}>{attack.source.country}</Text>
                    <Text style={styles.arrow}>→</Text>
                    <Text style={styles.routeText}>{attack.target.country}</Text>
                  </View>
                  <Text style={styles.volume}>{attack.volume.toLocaleString()} req/s</Text>
                </View>
              ))
          )}
        </ScrollView>
      </View>

      {/* Bottom Alert */}
      <TouchableOpacity style={styles.alertButton}>
        <Text style={styles.alertButtonText}>VIEW ON GLOBE →</Text>
      </TouchableOpacity>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#020617',
  },
  header: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    padding: 16,
    borderBottomWidth: 1,
    borderBottomColor: '#00f2ff20',
  },
  headerLeft: {
    flexDirection: 'column',
  },
  logo: {
    fontSize: 18,
    fontWeight: 'bold',
    color: '#00f2ff',
  },
  subtitle: {
    fontSize: 10,
    color: '#666',
    marginTop: 2,
  },
  statusContainer: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderRadius: 20,
    backgroundColor: '#00000060',
    borderWidth: 1,
    borderColor: '#333',
  },
  statusDot: {
    width: 8,
    height: 8,
    borderRadius: 4,
  },
  statusText: {
    fontSize: 10,
    color: '#888',
    fontWeight: '600',
  },
  statsGrid: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    padding: 16,
    gap: 8,
  },
  statBox: {
    flex: 1,
    alignItems: 'center',
    padding: 12,
    borderRadius: 8,
    backgroundColor: '#00000040',
    borderWidth: 1,
  },
  statValue: {
    fontSize: 24,
    fontWeight: 'bold',
  },
  statLabel: {
    fontSize: 10,
    color: '#666',
    marginTop: 4,
  },
  feedContainer: {
    flex: 1,
    padding: 16,
  },
  feedTitle: {
    fontSize: 12,
    fontWeight: 'bold',
    color: '#00f2ff',
    marginBottom: 12,
    letterSpacing: 1,
  },
  feedScroll: {
    flex: 1,
  },
  emptyState: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: 40,
  },
  emptyText: {
    color: '#666',
    fontSize: 14,
  },
  attackItem: {
    padding: 12,
    marginBottom: 8,
    borderRadius: 8,
    backgroundColor: '#00000040',
    borderWidth: 1,
    borderColor: '#1a1a1a',
  },
  attackHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 8,
  },
  typeBadge: {
    paddingHorizontal: 8,
    paddingVertical: 4,
    borderRadius: 4,
  },
  typeText: {
    fontSize: 10,
    fontWeight: 'bold',
  },
  confidence: {
    fontSize: 12,
    color: '#888',
  },
  attackRoute: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    marginBottom: 4,
  },
  routeText: {
    fontSize: 14,
    color: '#fff',
  },
  arrow: {
    fontSize: 14,
    color: '#00f2ff',
  },
  volume: {
    fontSize: 12,
    color: '#666',
  },
  alertButton: {
    margin: 16,
    padding: 16,
    borderRadius: 8,
    backgroundColor: '#00f2ff20',
    borderWidth: 1,
    borderColor: '#00f2ff',
    alignItems: 'center',
  },
  alertButtonText: {
    fontSize: 14,
    fontWeight: 'bold',
    color: '#00f2ff',
    letterSpacing: 1,
  },
});
