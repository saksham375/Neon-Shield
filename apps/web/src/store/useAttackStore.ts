import { create } from 'zustand';

export interface FeatureContribution {
  name: string;
  display_name: string;
  value: number;
  unit?: string;
  contribution: number;
  impact: 'HIGH' | 'MEDIUM' | 'LOW';
  direction: 'increases' | 'decreases';
  description?: string;
}

export interface MitigationAction {
  id: string;
  timestamp: string;
  action: string;
  ip: string;
  attackId?: string;
  notes?: string;
  result: { success: boolean; mock?: boolean; message?: string };
  actor: string;
}

export interface Incident {
  id: string;
  title: string;
  severity: 'CRITICAL' | 'HIGH' | 'MEDIUM' | 'LOW';
  status: 'OPEN' | 'INVESTIGATING' | 'MITIGATED' | 'RESOLVED';
  created_at: string;
  updated_at: string;
  created_by: string;
  attack_ids: string[];
  source_countries: string[];
  attack_types: string[];
  volume_peak: number;
  description: string;
  timeline: Array<{
    timestamp: string;
    actor: string;
    action: string;
    detail: string;
  }>;
}

export interface Attack {
  id: string;
  timestamp: string;
  source: {
    ip?: string;
    ipHash?: string;
    lat: number;
    lng: number;
    country: string;
    city?: string;
    isp?: string;
    asn?: string;
  };
  target: {
    ip?: string;
    ipHash?: string;
    lat: number;
    lng: number;
    country: string;
    city?: string;
  };
  type: 'udp_flood' | 'syn_flood' | 'http_flood' | 'unknown';
  confidence: number;
  volume: number;
  ppsHistory: number[];
  protocol?: string;
  packetSize?: number;
  
  // Explainability fields (NEW)
  probabilities?: {
    udp_flood: number;
    syn_flood: number;
    http_flood: number;
    unknown: number;
  };
  featureContributions?: Record<string, number>;
  topFeatures?: FeatureContribution[];
  explanationText?: string;
  thresholdUsed?: number;
  
  metadata?: Record<string, any>;
}

export interface AttackStats {
  total_attacks: number;
  active_threats: number;
  countries_affected: number;
  udp_floods: number;
  syn_floods: number;
  http_floods: number;
}

interface AttackState {
  attacks: Attack[];
  stats: AttackStats;
  selectedAttackId: string | null;
  focusLatLng: { lat: number; lng: number } | null;
  filteredContinent: string | null;
  filteredAttackType: string | null;
  filteredSourceCountry: string | null;
  squelchLowConfidence: boolean;
  mitigationLog: MitigationAction[];
  incidents: Incident[];
  addAttack: (attack: Attack) => void;
  removeAttack: (id: string) => void;
  selectAttack: (id: string | null) => void;
  setFilteredContinent: (continent: string | null) => void;
  setFilteredAttackType: (type: string | null) => void;
  setFilteredSourceCountry: (country: string | null) => void;
  toggleSquelch: () => void;
  updateStats: (stats: Partial<AttackStats>) => void;
  clearAttacks: () => void;
  getRecentAttacks: (count: number) => Attack[];
  addMitigationAction: (action: MitigationAction) => void;
  addIncident: (incident: Incident) => void;
  updateIncident: (id: string, updates: Partial<Incident>) => void;
  removeIncident: (id: string) => void;
}

const defaultStats: AttackStats = {
  total_attacks: 0,
  active_threats: 0,
  countries_affected: 0,
  udp_floods: 0,
  syn_floods: 0,
  http_floods: 0,
};

export const useAttackStore = create<AttackState>((set, get) => ({
  attacks: [],
  stats: defaultStats,
  selectedAttackId: null,
  focusLatLng: null,
  filteredContinent: null,
  filteredAttackType: null,
  filteredSourceCountry: null,
  squelchLowConfidence: false,
  mitigationLog: [],
  incidents: [],

  addAttack: (attack) =>
    set((state) => {
      const existingIndex = state.attacks.findIndex((a) => a.id === attack.id);

      let newAttacks: Attack[];
      if (existingIndex >= 0) {
        newAttacks = [...state.attacks];
        const existing = newAttacks[existingIndex];
        newAttacks[existingIndex] = {
          ...existing,
          volume: attack.volume,
          ppsHistory: [...existing.ppsHistory, attack.volume].slice(-10),
        };
      } else {
        newAttacks = [...state.attacks.slice(-99), { ...attack, ppsHistory: [attack.volume] }];
      }

      const newStats = { ...state.stats };
      newStats.total_attacks = existingIndex >= 0 ? state.stats.total_attacks : state.stats.total_attacks + 1;

      if (existingIndex < 0) {
        if (attack.type === 'udp_flood') newStats.udp_floods += 1;
        if (attack.type === 'syn_flood') newStats.syn_floods += 1;
        if (attack.type === 'http_flood') newStats.http_floods += 1;
      }

      const countries = new Set(newAttacks.map((a) => a.target?.country).filter(Boolean));
      newStats.countries_affected = countries.size;
      newStats.active_threats = newAttacks.filter(
        (a) => new Date(a.timestamp).getTime() > Date.now() - 60000
      ).length;

      return { attacks: newAttacks, stats: newStats };
    }),

  removeAttack: (id) =>
    set((state) => {
      const newAttacks = state.attacks.filter((a) => a.id !== id);
      const wasSelected = state.selectedAttackId === id;

      const newStats = { ...state.stats };
      newStats.udp_floods = newAttacks.filter((a) => a.type === 'udp_flood').length;
      newStats.syn_floods = newAttacks.filter((a) => a.type === 'syn_flood').length;
      newStats.http_floods = newAttacks.filter((a) => a.type === 'http_flood').length;

      const countries = new Set(newAttacks.map((a) => a.target?.country).filter(Boolean));
      newStats.countries_affected = countries.size;
      newStats.active_threats = newAttacks.filter(
        (a) => new Date(a.timestamp).getTime() > Date.now() - 60000
      ).length;

      return {
        attacks: newAttacks,
        selectedAttackId: wasSelected ? null : state.selectedAttackId,
        focusLatLng: wasSelected ? null : state.focusLatLng,
        stats: newStats,
      };
    }),

  selectAttack: (id) =>
    set((state) => {
      if (id === null || state.selectedAttackId === id) {
        return { selectedAttackId: null, focusLatLng: null };
      }
      const attack = state.attacks.find((a) => a.id === id);
      if (!attack) return {};
      return {
        selectedAttackId: id,
        focusLatLng: { lat: attack.target.lat, lng: attack.target.lng },
      };
    }),

  setFilteredContinent: (continent) =>
    set((state) => ({
      filteredContinent: state.filteredContinent === continent ? null : continent,
    })),

  setFilteredAttackType: (type) =>
    set((state) => ({
      filteredAttackType: state.filteredAttackType === type ? null : type,
    })),

  setFilteredSourceCountry: (country) =>
    set((state) => {
      if (state.filteredSourceCountry === country) {
        return { filteredSourceCountry: null, focusLatLng: null };
      }
      // Find the first attack from this country to get coordinates
      const attack = state.attacks.find(a => a.source?.country === country);
      return {
        filteredSourceCountry: country,
        focusLatLng: attack ? { lat: attack.source.lat, lng: attack.source.lng } : state.focusLatLng,
      };
    }),

  toggleSquelch: () =>
    set((state) => ({
      squelchLowConfidence: !state.squelchLowConfidence,
    })),

  updateStats: (newStats) =>
    set((state) => ({
      stats: { ...state.stats, ...newStats },
    })),

  clearAttacks: () => set({ attacks: [], stats: defaultStats, selectedAttackId: null, focusLatLng: null, filteredContinent: null, filteredAttackType: null, filteredSourceCountry: null }),

  getRecentAttacks: (count) => {
    const { attacks } = get();
    return attacks.slice(-count);
  },

  addMitigationAction: (action) =>
    set((state) => ({
      mitigationLog: [action, ...state.mitigationLog].slice(0, 100),
    })),

  addIncident: (incident) =>
    set((state) => {
      const exists = state.incidents.some((i) => i.id === incident.id);
      if (exists) return state;
      return { incidents: [incident, ...state.incidents] };
    }),

  updateIncident: (id, updates) =>
    set((state) => ({
      incidents: state.incidents.map((i) =>
        i.id === id ? { ...i, ...updates } : i
      ),
    })),

  removeIncident: (id) =>
    set((state) => ({
      incidents: state.incidents.filter((i) => i.id !== id),
    })),
}));
