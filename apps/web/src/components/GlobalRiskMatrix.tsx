'use client';

import { memo, useMemo, useState, useEffect } from 'react';
import { useAttackStore, Attack } from '@/store/useAttackStore';

interface RegionData {
  country: string;
  flag: string;
  risk: 'CRITICAL' | 'HIGH' | 'MED' | 'LOW';
  eps: number;
  delta: number;
  history: number[];
  topType: string;
  volume: number;
}

const RISK_STYLES: Record<string, { bg: string; text: string }> = {
  CRITICAL: { bg: 'bg-red-500/15', text: 'text-red-400' },
  HIGH: { bg: 'bg-amber-500/15', text: 'text-amber-400' },
  MED: { bg: 'bg-blue-500/15', text: 'text-blue-400' },
  LOW: { bg: 'bg-white/5', text: 'text-text-dim' },
};

const FLAGS: Record<string, string> = {
  US: '🇺🇸', CN: '🇨🇳', RU: '🇷🇺', JP: '🇯🇵', KR: '🇰🇷', DE: '🇩🇪', FR: '🇫🇷',
  GB: '🇬🇧', IN: '🇮🇳', BR: '🇧🇷', AU: '🇦🇺', CA: '🇨🇦', UA: '🇺🇦', NL: '🇳🇱',
  SG: '🇸🇬', HK: '🇭🇰', IL: '🇮🇱', SE: '🇸🇪', NO: '🇳🇴', FI: '🇫🇮', PL: '🇵🇱',
  ZA: '🇿🇦', NG: '🇳🇬', KE: '🇰🇪', BD: '🇧🇩', PK: '🇵🇰', AR: '🇦🇷', BY: '🇧🇾',
};

function MiniSparkline({ data, color, width = 48, height = 14 }: { data: number[]; color: string; width?: number; height?: number }) {
  if (data.length < 2) return <svg width={width} height={height} />;
  const max = Math.max(...data, 1);
  const step = width / (data.length - 1);
  const points = data.map((v, i) => `${i * step},${height - (v / max) * (height - 2) - 1}`).join(' ');

  return (
    <svg width={width} height={height} className="shrink-0">
      <defs>
        <linearGradient id={`spark-${color.replace('#', '')}`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={color} stopOpacity="0.3" />
          <stop offset="100%" stopColor={color} stopOpacity="0" />
        </linearGradient>
      </defs>
      <polyline fill="none" stroke={color} strokeWidth="1" points={points} opacity={0.7} />
    </svg>
  );
}

function DeltaBadge({ delta }: { delta: number }) {
  const isUp = delta > 5;
  const isDown = delta < -5;
  return (
    <span className={`text-[9px] font-mono ${isUp ? 'text-red-400' : isDown ? 'text-emerald-400' : 'text-text-dim'}`}>
      {isUp ? '↑' : isDown ? '↓' : '→'} {isUp ? '+' : ''}{delta}%
    </span>
  );
}

export const GlobalRiskMatrix = memo(function GlobalRiskMatrix() {
  const attacks = useAttackStore((s) => s.attacks);
  const setFilteredSourceCountry = useAttackStore((s) => s.setFilteredSourceCountry);
  const filteredSourceCountry = useAttackStore((s) => s.filteredSourceCountry);
  const [tick, setTick] = useState(0);

  // Refresh every 2 seconds for live deltas
  useEffect(() => {
    const interval = setInterval(() => setTick(t => t + 1), 2000);
    return () => clearInterval(interval);
  }, []);

  const regionData = useMemo<RegionData[]>(() => {
    const now = Date.now();
    const WINDOW = 30000;
    const PREV_WINDOW = 60000;

    const map = new Map<string, {
      count: number;
      recent: number;
      prev: number;
      history: number[];
      types: Record<string, number>;
      totalVolume: number;
    }>();

    // Build 10-second bucket history per country
    for (let i = 9; i >= 0; i--) {
      const bucketStart = now - (i + 1) * 1000;
      const bucketEnd = now - i * 1000;
      attacks.forEach(a => {
        const c = a.source?.country;
        if (!c) return;
        const ts = new Date(a.timestamp).getTime();
        if (ts >= bucketStart && ts < bucketEnd) {
          if (!map.has(c)) map.set(c, { count: 0, recent: 0, prev: 0, history: [], types: {}, totalVolume: 0 });
          const entry = map.get(c)!;
          entry.count += 1;
          entry.history.push(1);
          entry.types[a.type] = (entry.types[a.type] || 0) + 1;
          entry.totalVolume += a.volume;
        }
      });
      // Pad zeros for countries with no attacks in this bucket
      map.forEach((entry, c) => {
        if (entry.history.length < 10 - i) entry.history.push(0);
      });
    }

    // Compute recent vs prev windows
    attacks.forEach(a => {
      const c = a.source?.country;
      if (!c) return;
      const age = now - new Date(a.timestamp).getTime();
      if (!map.has(c)) map.set(c, { count: 0, recent: 0, prev: 0, history: [], types: {}, totalVolume: 0 });
      const entry = map.get(c)!;
      if (age < WINDOW) entry.recent += 1;
      else if (age < PREV_WINDOW) entry.prev += 1;
    });

    return Array.from(map.entries())
      .map(([country, data]) => {
        const risk: 'CRITICAL' | 'HIGH' | 'MED' | 'LOW' = data.count > 15 ? 'CRITICAL' : data.count > 8 ? 'HIGH' : data.count > 3 ? 'MED' : 'LOW';
        const delta = data.prev > 0
          ? Math.round(((data.recent - data.prev) / data.prev) * 100)
          : data.recent > 0 ? 100 : 0;
        const topType = Object.entries(data.types).sort((a, b) => b[1] - a[1])[0]?.[0] || 'unknown';
        return {
          country,
          flag: FLAGS[country] || '🏳️',
          risk,
          eps: data.count,
          delta,
          history: data.history.slice(-10),
          topType,
          volume: Math.round(data.totalVolume / Math.max(data.count, 1)),
        };
      })
      .sort((a, b) => {
        const riskOrder: Record<string, number> = { CRITICAL: 0, HIGH: 1, MED: 2, LOW: 3 };
        return riskOrder[a.risk] - riskOrder[b.risk] || b.eps - a.eps;
      })
      .slice(0, 8);
  }, [attacks, tick]);

  if (regionData.length === 0) {
    return (
      <div className="p-4 text-[11px] text-text-dim/60 text-center">
        Awaiting threat data...
      </div>
    );
  }

  return (
    <div className="p-2">
      {/* Column Headers */}
      <div className="flex items-center gap-2 px-2 py-1.5 text-[8px] font-semibold text-text-dim uppercase tracking-wider border-b border-white/[0.06] mb-1">
        <span className="w-5" />
        <span className="w-14">Country</span>
        <span className="w-14 text-center">Risk</span>
        <span className="w-8 text-right">EPS</span>
        <span className="w-8 text-right">Δ</span>
        <span className="flex-1 text-center">Trend (10s)</span>
        <span className="w-10 text-right">Vector</span>
      </div>

      {/* Rows */}
      <div className="space-y-0.5">
        {regionData.map((r) => {
          const isActive = filteredSourceCountry === r.country;
          const riskStyle = RISK_STYLES[r.risk];
          const vectorLabel = r.topType.replace('_flood', '').replace('unknown', 'UNK').toUpperCase();

          return (
            <div
              key={r.country}
              onClick={() => setFilteredSourceCountry(r.country)}
              className={`flex items-center gap-2 px-2 py-1.5 rounded-lg cursor-pointer transition-all duration-200 ${
                isActive
                  ? 'bg-accent/10 border border-accent/20'
                  : 'hover:bg-white/[0.03] border border-transparent'
              }`}
            >
              {/* Flag */}
              <span className="w-5 text-center text-[11px]">{r.flag}</span>

              {/* Country */}
              <span className="w-14 text-[11px] font-mono text-text-primary font-medium">{r.country}</span>

              {/* Risk Badge */}
              <span className={`w-14 flex justify-center`}>
                <span className={`text-[8px] font-bold px-1.5 py-0.5 rounded-full ${riskStyle.bg} ${riskStyle.text}`}>
                  {r.risk}
                </span>
              </span>

              {/* EPS */}
              <span className="w-8 text-[11px] font-mono text-text-primary text-right">{r.eps}</span>

              {/* Delta */}
              <span className="w-8 text-right">
                <DeltaBadge delta={r.delta} />
              </span>

              {/* Sparkline */}
              <span className="flex-1 flex justify-center">
                <MiniSparkline
                  data={r.history}
                  color={r.risk === 'CRITICAL' ? '#EF4444' : r.risk === 'HIGH' ? '#F59E0B' : '#60A5FA'}
                />
              </span>

              {/* Vector */}
              <span className="w-10 text-[8px] font-mono text-text-dim text-right">{vectorLabel}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
});
