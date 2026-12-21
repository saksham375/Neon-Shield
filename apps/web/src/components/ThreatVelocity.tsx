'use client';

import { memo, useMemo, useState, useEffect } from 'react';
import { useAttackStore } from '@/store/useAttackStore';
import { getContinent, CONTINENT_LABELS } from '@/lib/continentUtils';

type AttackPhase = 'Saturating' | 'Peak' | 'Waning' | 'Idle';

function computePhase(attackCount: number, prevCount: number): AttackPhase {
  if (attackCount === 0) return 'Idle';
  if (prevCount === 0) return 'Saturating';
  const ratio = attackCount / prevCount;
  if (ratio > 1.15) return 'Saturating';
  if (ratio < 0.85) return 'Waning';
  return 'Peak';
}

const PHASE_STYLES: Record<AttackPhase, { bg: string; border: string; text: string; icon: string }> = {
  Saturating: { bg: 'bg-red-500/15', border: 'border-red-500/30', text: 'text-red-400', icon: '↗' },
  Peak: { bg: 'bg-amber-500/15', border: 'border-amber-500/30', text: 'text-amber-400', icon: '→' },
  Waning: { bg: 'bg-emerald-500/15', border: 'border-emerald-500/30', text: 'text-emerald-400', icon: '↘' },
  Idle: { bg: 'bg-white/5', border: 'border-white/10', text: 'text-text-dim', icon: '·' },
};

function MicroSparkline({ data, color, width = 60, height = 20 }: { data: number[]; color: string; width?: number; height?: number }) {
  if (data.length < 2) return <svg width={width} height={height} />;
  const max = Math.max(...data, 1);
  const step = width / (data.length - 1);
  const points = data.map((v, i) => `${i * step},${height - (v / max) * (height - 2) - 1}`).join(' ');

  return (
    <svg width={width} height={height} className="shrink-0">
      <polyline fill="none" stroke={color} strokeWidth="1.5" points={points} opacity={0.6} />
    </svg>
  );
}

function DeltaIndicator({ current, previous }: { current: number; previous: number }) {
  if (previous === 0 && current === 0) return <span className="text-[10px] font-mono text-text-dim">—</span>;
  const pct = previous > 0 ? Math.round(((current - previous) / previous) * 100) : current > 0 ? 100 : 0;
  const isUp = pct > 0;
  const isDown = pct < 0;

  return (
    <span className={`text-[10px] font-mono ${isUp ? 'text-red-400' : isDown ? 'text-emerald-400' : 'text-text-dim'}`}>
      {isUp ? '↗' : isDown ? '↘' : '→'} {isUp ? '+' : ''}{pct}%
    </span>
  );
}

export const ThreatVelocity = memo(function ThreatVelocity() {
  const attacks = useAttackStore((s) => s.attacks);
  const [recentCounts, setRecentCounts] = useState<number[]>([]);

  // Compute velocity window every second
  useEffect(() => {
    const compute = () => {
      const now = Date.now();
      const window10s = attacks.filter(a => now - new Date(a.timestamp).getTime() < 10000).length;
      const window30s = attacks.filter(a => now - new Date(a.timestamp).getTime() < 30000).length;
      const window60s = attacks.filter(a => now - new Date(a.timestamp).getTime() < 60000).length;
      setRecentCounts(prev => [...prev.slice(-29), window10s]);
    };
    compute();
    const interval = setInterval(compute, 1000);
    return () => clearInterval(interval);
  }, [attacks]);

  const velocity = useMemo(() => {
    const now = Date.now();
    const currentWindow = attacks.filter(a => now - new Date(a.timestamp).getTime() < 30000).length;
    const prevWindow = attacks.filter(a => {
      const age = now - new Date(a.timestamp).getTime();
      return age >= 30000 && age < 60000;
    }).length;

    const eps = recentCounts.length > 0 ? recentCounts[recentCounts.length - 1] : 0;
    const phase = computePhase(currentWindow, prevWindow);
    const phaseStyle = PHASE_STYLES[phase];

    return { currentWindow, prevWindow, eps, phase, phaseStyle };
  }, [attacks, recentCounts]);

  // Region breakdown with micro-sparklines
  const regionData = useMemo(() => {
    const now = Date.now();
    const regionCounts: Record<string, { count: number; history: number[] }> = {};

    // Get last 10 seconds of data per region in 1s buckets
    for (let i = 9; i >= 0; i--) {
      const bucketStart = now - (i + 1) * 1000;
      const bucketEnd = now - i * 1000;
      const bucketAttacks = attacks.filter(a => {
        const ts = new Date(a.timestamp).getTime();
        return ts >= bucketStart && ts < bucketEnd;
      });
      
      bucketAttacks.forEach(a => {
        const continent = getContinent(a.source?.country || '??');
        if (!regionCounts[continent]) regionCounts[continent] = { count: 0, history: [] };
        regionCounts[continent].count += 1;
      });

      // Add zero counts for regions with no attacks in this bucket
      Object.keys(regionCounts).forEach(c => {
        if (!bucketAttacks.some(a => getContinent(a.source?.country || '??') === c)) {
          regionCounts[c].history.push(0);
        }
      });
    }

    // Rebuild history properly
    const finalCounts: Record<string, { count: number; history: number[] }> = {};
    for (let i = 9; i >= 0; i--) {
      const bucketStart = now - (i + 1) * 1000;
      const bucketEnd = now - i * 1000;
      const bucketAttacks = attacks.filter(a => {
        const ts = new Date(a.timestamp).getTime();
        return ts >= bucketStart && ts < bucketEnd;
      });
      
      Object.keys(finalCounts).forEach(c => {
        finalCounts[c].history.push(0);
      });

      bucketAttacks.forEach(a => {
        const continent = getContinent(a.source?.country || '??');
        if (!finalCounts[continent]) finalCounts[continent] = { count: 0, history: [] };
        finalCounts[continent].count += 1;
        finalCounts[continent].history[finalCounts[continent].history.length - 1] += 1;
      });
    }

    return Object.entries(finalCounts)
      .sort((a, b) => b[1].count - a[1].count)
      .slice(0, 4)
      .map(([code, data]) => ({
        code,
        label: CONTINENT_LABELS[code] || code,
        count: data.count,
        history: data.history,
      }));
  }, [attacks]);

  return (
    <div className="p-4">
      {/* EPS + Phase */}
      <div className="flex items-center justify-between mb-4">
        <div>
          <div className="text-[10px] text-text-dim mb-0.5">Events / 30s</div>
          <div className="flex items-center gap-2">
            <span className="text-[20px] font-mono font-bold text-text-primary">{velocity.currentWindow}</span>
            <DeltaIndicator current={velocity.currentWindow} previous={velocity.prevWindow} />
          </div>
        </div>
        <div className={`px-3 py-1.5 rounded-lg border text-[10px] font-bold ${velocity.phaseStyle.bg} ${velocity.phaseStyle.border} ${velocity.phaseStyle.text}`}>
          <span className="mr-1">{velocity.phaseStyle.icon}</span>
          {velocity.phase}
        </div>
      </div>

      {/* Region Micro-Sparklines */}
      <div className="space-y-2.5">
        <div className="text-[10px] text-text-dim uppercase tracking-wider">Regional Velocity (10s)</div>
        {regionData.length === 0 ? (
          <div className="text-[10px] text-text-dim/60">No data</div>
        ) : (
          regionData.map((r) => (
            <div key={r.code} className="flex items-center gap-2">
              <span className="text-[10px] text-text-dim w-6 text-right">{r.code}</span>
              <div className="flex-1 h-[3px] bg-white/5 rounded-full overflow-hidden">
                <div
                  className="h-full rounded-full transition-[width] duration-500"
                  style={{ width: `${Math.min(r.count * 10, 100)}%`, backgroundColor: '#60A5FA' }}
                />
              </div>
              <span className="text-[10px] font-mono text-text-primary w-6 text-right">{r.count}</span>
              <MicroSparkline data={r.history} color="#60A5FA" width={50} height={16} />
            </div>
          ))
        )}
      </div>
    </div>
  );
});
