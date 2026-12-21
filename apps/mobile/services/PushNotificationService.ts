import * as Notifications from 'expo-notifications';
import * as Device from 'expo-device';
import { Platform } from 'react-native';

// Configure notification handler
Notifications.setNotificationHandler({
  handleNotification: async () => ({
    shouldShowAlert: true,
    shouldPlaySound: true,
    shouldSetBadge: true,
  }),
});

export interface PushNotificationConfig {
  onNotificationReceived?: (notification: Notifications.Notification) => void;
  onNotificationTapped?: (response: Notifications.NotificationResponse) => void;
}

export class PushNotificationService {
  private expoPushToken: string | null = null;
  private config: PushNotificationConfig;

  constructor(config: PushNotificationConfig = {}) {
    this.config = config;
  }

  async initialize(): Promise<string | null> {
    if (!Device.isDevice) {
      console.warn('Push notifications require a physical device');
      return null;
    }

    // Check existing permissions
    const { status: existingStatus } = await Notifications.getPermissionsAsync();
    let finalStatus = existingStatus;

    // Request permissions if not granted
    if (existingStatus !== 'granted') {
      const { status } = await Notifications.requestPermissionsAsync();
      finalStatus = status;
    }

    if (finalStatus !== 'granted') {
      console.warn('Push notification permissions not granted');
      return null;
    }

    // Get Expo push token
    try {
      const tokenData = await Notifications.getExpoPushTokenAsync();
      this.expoPushToken = tokenData.data;

      // Configure for Android
      if (Platform.OS === 'android') {
        await Notifications.setNotificationChannelAsync('ddos-alerts', {
          name: 'DDoS Attack Alerts',
          importance: Notifications.AndroidImportance.HIGH,
          vibrationPattern: [0, 250, 250, 250],
          lightColor: '#00f2ff',
        });
      }

      // Set up listeners
      this.setupListeners();

      return this.expoPushToken;
    } catch (error) {
      console.error('Failed to get push token:', error);
      return null;
    }
  }

  private setupListeners() {
    // Handle notification received while app is in foreground
    Notifications.addNotificationReceivedListener((notification) => {
      console.log('Notification received:', notification);
      this.config.onNotificationReceived?.(notification);
    });

    // Handle notification tapped
    Notifications.addNotificationResponseReceivedListener((response) => {
      console.log('Notification tapped:', response);
      this.config.onNotificationTapped?.(response);
    });
  }

  async sendLocalNotification(title: string, body: string, data?: any) {
    await Notifications.scheduleNotificationAsync({
      content: {
        title,
        body,
        data: data || {},
        sound: true,
        ...(Platform.OS === 'android' && { channelId: 'ddos-alerts' }),
      },
      trigger: null, // Send immediately
    });
  }

  async sendAttackAlert(attack: {
    type: string;
    sourceCountry: string;
    targetCountry: string;
    confidence: number;
    packetsPerSecond: number;
  }) {
    const title = `🚨 ${attack.type.replace('_', ' ').toUpperCase()} Detected`;
    const body = `Attack from ${attack.sourceCountry} → ${attack.targetCountry} | ${(attack.confidence * 100).toFixed(0)}% confidence | ${attack.packetsPerSecond.toLocaleString()} pps`;

    await this.sendLocalNotification(title, body, {
      type: 'attack_alert',
      attack,
    });
  }

  async sendCriticalAlert(message: string) {
    await this.sendLocalNotification(
      '🔴 CRITICAL ALERT',
      message,
      { type: 'critical_alert' }
    );
  }

  getExpoPushToken(): string | null {
    return this.expoPushToken;
  }
}

// Singleton instance
let instance: PushNotificationService | null = null;

export function getPushNotificationService(config?: PushNotificationConfig): PushNotificationService {
  if (!instance) {
    instance = new PushNotificationService(config);
  }
  return instance;
}
