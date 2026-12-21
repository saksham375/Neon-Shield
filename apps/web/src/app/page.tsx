'use client';

import { useSocket } from '@/hooks/useSocket';
import { useAttackStore } from '@/store/useAttackStore';
import { useMemo, useState } from 'react';
import { SystemStatus } from '@/components/SystemStatus';
import { motion, AnimatePresence } from 'framer-motion';
import { GlobeCanvas } from '@/components/globe/GlobeCanvas';
import { EntityInspector } from '@/components/EntityInspector';
import { ThreatGeography } from '@/components/ThreatGeography';
import { EventWaterfall } from '@/components/EventWaterfall';
import { ExpandableModule } from '@/components/ui/ExpandableModule';
import { getContinent, CONTINENT_LABELS } from '@/lib/continentUtils';
import { GlobalRiskMatrix } from '@/components/GlobalRiskMatrix';
import { VectorIntelligence } from '@/components/VectorIntelligence';
import { AttackSignature } from '@/components/AttackSignature';
import { AttackLifecycle } from '@/components/AttackLifecycle';
import { InfrastructureTelemetry } from '@/components/InfrastructureTelemetry';
import { AttackerProfile } from '@/components/AttackerProfile';
import { TargetAnalysis } from '@/components/TargetAnalysis';
import { MitigationControls } from '@/components/MitigationControls';
import { IncidentPanel } from '@/components/IncidentPanel';

const PREMIUM_SPRING = { type: 'spring' as const, stiffness: 300, damping: 30, mass: 1 };

export default function Dashboard() {
  const { isConnected } = useSocket();
  const attacks = useAttackStore((state) => state.attacks);
  const stats = useAttackStore((state) => state.stats);
  const selectedAttackId = useAttackStore((state) => state.selectedAttackId);
  const incidents = useAttackStore((state) => state.incidents);
  const [activeLeftModule, setActiveLeftModule] = useState<string | null>('geo-intel');
  const [activeRightModule, setActiveRightModule] = useState<string | null>('attacker-profile');

  const threatLevel = useMemo(() => {
    const t = stats.active_threats;
    if (t === 0) return { label: 'LOW' as const, color: 'text-safe', bar: 'bg-safe', pct: 15 };
    if (t < 5) return { label: 'MED' as const, color: 'text-warning', bar: 'bg-warning', pct: 45 };
    return { label: 'HIGH' as const, color: 'text-critical', bar: 'bg-critical', pct: 95 };
  }, [stats.active_threats]);

  const uniqueCountries = useMemo(() => {
    return new Set(attacks.map((a) => a.target?.country).filter(Boolean)).size;
  }, [attacks]);

  const topRegions = useMemo(() => {
    const now = Date.now();
    const RECENT_WINDOW = 30000;
    const PREV_WINDOW = 60000;

    const map = new Map<string, { count: number; recent: number; prev: number }>();
    attacks.forEach(a => {
      const c = a.target?.country;
      if (!c) return;
      const entry = map.get(c) || { count: 0, recent: 0, prev: 0 };
      entry.count += 1;
      const age = now - new Date(a.timestamp).getTime();
      if (age < RECENT_WINDOW) entry.recent += 1;
      else if (age < PREV_WINDOW) entry.prev += 1;
      map.set(c, entry);
    });

    return Array.from(map.entries())
      .sort((a, b) => b[1].count - a[1].count)
      .slice(0, 5)
      .map(([country, data]) => {
        const pct = attacks.length > 0 ? Math.round((data.count / attacks.length) * 100) : 0;
        const delta = data.prev > 0
          ? Math.round(((data.recent - data.prev) / data.prev) * 100)
          : data.recent > 0 ? 100 : 0;
        const risk = data.count > 10 ? 'CRITICAL' : data.count > 5 ? 'HIGH' : data.count > 2 ? 'MED' : 'LOW';
        return { country, count: data.count, pct, delta, risk };
      });
  }, [attacks]);

  const protocolDist = useMemo(() => {
    const total = stats.total_attacks || 1;
    return [
      { label: 'UDP', count: stats.udp_floods, pct: Math.round((stats.udp_floods / total) * 100), color: '#FBBF24' },
      { label: 'SYN', count: stats.syn_floods, pct: Math.round((stats.syn_floods / total) * 100), color: '#FB923C' },
      { label: 'HTTP', count: stats.http_floods, pct: Math.round((stats.http_floods / total) * 100), color: '#F87171' },
    ];
  }, [stats]);

  // ── STATUS COMPUTATIONS ──────────────────────────────────────
  const geo1Status = useMemo<'critical' | 'warning' | 'safe'>(() => {
    if (topRegions.some(r => r.risk === 'CRITICAL')) return 'critical';
    if (topRegions.some(r => r.risk === 'HIGH')) return 'warning';
    return 'safe';
  }, [topRegions]);

  const sankeyStatus = useMemo<'critical' | 'warning' | 'safe'>(() => {
    if (stats.active_threats > 5) return 'critical';
    if (stats.active_threats > 0) return 'warning';
    return 'safe';
  }, [stats.active_threats]);

  const vecStatus = useMemo<'critical' | 'warning' | 'safe'>(() => {
    if (stats.http_floods > 0) return 'critical';
    if (stats.syn_floods > 0) return 'warning';
    return 'safe';
  }, [stats]);

  const velocityStatus = useMemo<'critical' | 'warning' | 'safe'>(() => {
    if (stats.active_threats > 10) return 'critical';
    if (stats.active_threats > 3) return 'warning';
    return 'safe';
  }, [stats.active_threats]);

  // ── SUMMARY COMPUTATIONS ─────────────────────────────────────
  const topRegion = topRegions[0];

  const dominantProto = useMemo(() => {
    return [...protocolDist].sort((a, b) => b.count - a.count)[0];
  }, [protocolDist]);

  const recentCount = useMemo(() => {
    const now = Date.now();
    return attacks.filter(a => now - new Date(a.timestamp).getTime() < 30000).length;
  }, [attacks]);

  const lastAttack = attacks[attacks.length - 1];

  const continentTop = useMemo(() => {
    const counts: Record<string, number> = {};
    attacks.forEach(a => {
      const c = getContinent(a.source?.country || '??');
      counts[c] = (counts[c] || 0) + 1;
    });
    const sorted = Object.entries(counts).sort((a, b) => b[1] - a[1]);
    return sorted[0] ? { code: sorted[0][0], label: CONTINENT_LABELS[sorted[0][0]] || sorted[0][0], count: sorted[0][1] } : null;
  }, [attacks]);

  return (
    <main className="h-screen w-screen bg-void text-text-primary overflow-hidden font-sans">
      {/* ── GLOBE ─────────────────────────────────────────────────── */}
      <div className="fixed inset-0 z-0 pt-[34px] pl-80" style={{ transform: 'translateZ(0)' }}>
        <GlobeCanvas />
      </div>

      {/* ── SYSTEM STATUS HEADER ──────────────────────────────────── */}
      <SystemStatus
        threatLevel={threatLevel.label}
        activeThreats={stats.active_threats}
        countriesAffected={uniqueCountries}
      />

      {/* ── LEFT PANEL — THE WATCHER (Macro View) ────────────────── */}
      <motion.aside
        initial={{ x: -60, opacity: 0 }}
        animate={{ x: 0, opacity: 1 }}
        transition={{ ...PREMIUM_SPRING, delay: 0.05 }}
        className="fixed left-0 top-[34px] bottom-0 w-80 z-40 glass-module rounded-r-none border-r-0 flex flex-col overflow-y-auto"
      >
        <div className="flex flex-col p-3">
          {/* 1. Global Risk Matrix */}
          <ExpandableModule
            id="risk-matrix"
            title="Global Risk Matrix"
            isActive={activeLeftModule === 'risk-matrix'}
            onToggle={() => setActiveLeftModule(activeLeftModule === 'risk-matrix' ? null : 'risk-matrix')}
            status={geo1Status}
            summary={
              topRegion
                ? <>Top: <span className="text-text-primary font-semibold">{topRegion.country}</span> ({topRegion.count} eps) · <span className={geo1Status === 'critical' ? 'text-critical' : geo1Status === 'warning' ? 'text-warning' : 'text-safe'}>{threatLevel.label}</span></>
                : 'No data'
            }
          >
            <div className="max-h-[260px] overflow-y-auto">
              <GlobalRiskMatrix />
            </div>
          </ExpandableModule>

          {/* 2. Vector Intelligence */}
          <ExpandableModule
            id="vector-intel"
            title="Vector Intelligence"
            isActive={activeLeftModule === 'vector-intel'}
            onToggle={() => setActiveLeftModule(activeLeftModule === 'vector-intel' ? null : 'vector-intel')}
            status={sankeyStatus}
            summary={
              <>
                Active: <span className="text-text-primary font-semibold">{attacks.length}</span> · Primary: <span className="text-text-primary font-semibold">{dominantProto?.label || '—'}</span>
              </>
            }
          >
            <div className="h-[200px] relative">
              <VectorIntelligence attacks={attacks} />
            </div>
          </ExpandableModule>

          {/* 3. Attack Signature */}
          <ExpandableModule
            id="attack-sig"
            title="Attack Signature"
            isActive={activeLeftModule === 'attack-sig'}
            onToggle={() => setActiveLeftModule(activeLeftModule === 'attack-sig' ? null : 'attack-sig')}
            status={vecStatus}
            summary={
              <>
                Dominant: <span className="text-text-primary font-semibold">{dominantProto?.label || '—'}</span> ({dominantProto?.pct || 0}%)
              </>
            }
          >
            <div className="flex flex-col items-center gap-2">
              <AttackSignature attacks={attacks} />
            </div>
          </ExpandableModule>

          {/* 4. Attack Lifecycle */}
          <ExpandableModule
            id="attack-lifecycle"
            title="Attack Lifecycle"
            isActive={activeLeftModule === 'attack-lifecycle'}
            onToggle={() => setActiveLeftModule(activeLeftModule === 'attack-lifecycle' ? null : 'attack-lifecycle')}
            status={velocityStatus}
            summary={
              <>
                <span className="text-text-primary font-semibold">{recentCount}</span> active · Pattern: <span className="text-text-primary font-semibold">{velocityStatus === 'critical' ? 'Burst' : velocityStatus === 'warning' ? 'Sustained' : 'Idle'}</span>
              </>
            }
          >
            <AttackLifecycle attacks={attacks} />
          </ExpandableModule>

          {/* 5. Infrastructure Telemetry */}
          <ExpandableModule
            id="infra-telemetry"
            title="Infrastructure Telemetry"
            isActive={activeLeftModule === 'infra-telemetry'}
            onToggle={() => setActiveLeftModule(activeLeftModule === 'infra-telemetry' ? null : 'infra-telemetry')}
            status="safe"
            summary={<>XGBoost: <span className="text-safe font-semibold">94%</span> · DL: <span className="text-accent font-semibold">Active</span></>}
          >
            <InfrastructureTelemetry />
          </ExpandableModule>
        </div>
      </motion.aside>

      {/* ── RIGHT PANEL — THE HUNTER (Micro View) ────────────────── */}
      <AnimatePresence>
        {selectedAttackId && (
          <motion.aside
            key="right-sidebar"
            initial={{ x: 320, opacity: 0 }}
            animate={{ x: 0, opacity: 1 }}
            exit={{ x: 320, opacity: 0 }}
            transition={PREMIUM_SPRING}
            className="fixed right-4 top-[46px] bottom-4 w-80 z-40 glass-module rounded-3xl shadow-2xl flex flex-col overflow-hidden"
          >
            {/* 1. Entity Inspector — Always visible */}
            <div className="shrink-0">
              <EntityInspector />
            </div>

            {/* 2. Attacker Profile (NEW) */}
            <ExpandableModule
              id="attacker-profile"
              title="Attacker Profile"
              isActive={activeRightModule === 'attacker-profile'}
              onToggle={() => setActiveRightModule(activeRightModule === 'attacker-profile' ? null : 'attacker-profile')}
              status="safe"
              summary="ASN, reputation, and persona analysis"
            >
              <AttackerProfile />
            </ExpandableModule>

            {/* 3. Target Analysis (NEW) */}
            <ExpandableModule
              id="target-analysis"
              title="Target Analysis"
              isActive={activeRightModule === 'target-analysis'}
              onToggle={() => setActiveRightModule(activeRightModule === 'target-analysis' ? null : 'target-analysis')}
              status="safe"
              summary="Service, port, and bandwidth impact"
            >
              <TargetAnalysis />
            </ExpandableModule>

            {/* 4. Geographic Distribution */}
            <ExpandableModule
              id="geo-dist"
              title="Geographic Distribution"
              isActive={activeRightModule === 'geo-dist'}
              onToggle={() => setActiveRightModule(activeRightModule === 'geo-dist' ? null : 'geo-dist')}
              status={attacks.length > 10 ? 'warning' : 'safe'}
              summary={
                continentTop
                  ? <>{continentTop.count} attacks from <span className="text-text-primary font-semibold">{continentTop.label}</span></>
                  : 'No data'
              }
            >
              <ThreatGeography attacks={attacks} />
            </ExpandableModule>

            {/* 5. Mitigation Controls (NEW) */}
            <ExpandableModule
              id="mitigation"
              title="Mitigation Controls"
              isActive={activeRightModule === 'mitigation'}
              onToggle={() => setActiveRightModule(activeRightModule === 'mitigation' ? null : 'mitigation')}
              status="safe"
              summary="Block, scrub, incident, export"
            >
              <MitigationControls />
            </ExpandableModule>

            {/* 6. Incidents */}
            <ExpandableModule
              id="incidents"
              title="Incidents"
              isActive={activeRightModule === 'incidents'}
              onToggle={() => setActiveRightModule(activeRightModule === 'incidents' ? null : 'incidents')}
              status={incidents.length > 0 ? 'warning' : 'safe'}
              summary={`${incidents.length} open`}
            >
              <IncidentPanel />
            </ExpandableModule>

            {/* 7. Event Feed */}
            <ExpandableModule
              id="event-feed"
              title="Event Feed"
              isActive={activeRightModule === 'event-feed'}
              onToggle={() => setActiveRightModule(activeRightModule === 'event-feed' ? null : 'event-feed')}
              status={attacks.length > 0 ? 'warning' : 'safe'}
              summary={
                lastAttack
                  ? <>{recentCount} recent · Last: <span className="text-text-primary font-semibold">{lastAttack.type.replace('_flood', '').toUpperCase()}</span></>
                  : 'No events'
              }
            >
              <EventWaterfall attacks={attacks} />
            </ExpandableModule>
          </motion.aside>
        )}
      </AnimatePresence>
    </main>
  );
}
