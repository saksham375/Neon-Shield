'use client';

import { memo, useMemo, useState, useEffect } from 'react';
import { Attack } from '@/store/useAttackStore';

type AttackPattern = 'Burst' | 'Sustained' | 'Escalating' | 'Business Hours' | 'Idle';

const PATTERN_STYLES: Record<AttackPattern, { bg: string; border: string; text: string; icon: string; desc: string }> = {
  Burst: { bg: 'bg-red-500/15', border: 'border-red-500/30', text: 'text-red-400', icon: '⚡', desc: 'Short, high-intensity spike' },
  Sustained: { bg: 'bg-amber-500/15', border: 'border-amber-500/30', text: 'text-amber-400', icon: '🔴', desc: 'Constant moderate traffic' },
  Escalating: { bg: 'bg-purple-500/15', border: 'border-purple-500/30', text: 'text-purple-400', icon: '📈', desc: 'Gradual increase over time' },
  'Business Hours': { bg: 'bg-blue-500/15', border: 'border-blue-500/30', text: 'text-blue-400', icon: '🕐', desc: 'Follows 9-5 pattern' },
  Idle: { bg: 'bg-white/5', border: 'border-white/10', text: 'text-text-dim', icon: '·', desc: 'No active threats' },
};

function classifyPattern(history: number[]): AttackPattern {
  if (history.length < 3 || history.every(v => v === 0)) return 'Idle';

  const total = history.reduce((s, v) => s + v, 0);
  const avg = total / history.length;
  const max = Math.max(...history);

  // Burst: max is > 3x average, and short duration
  if (max > avg * 3 && max > 5) return 'Burst';

  // Escalating: last 3 values are higher than first 3
  const firstThird = history.slice(0, Math.floor(history.length / 3));
  const lastThird = history.slice(-Math.floor(history.length / 3));
  const firstAvg = firstThird.reduce((s, v) => s + v, 0) / firstThird.length;
  const lastAvg = lastThird.reduce((s, v) => s + v, 0) / lastThird.length;
  if (lastAvg > firstAvg * 1.5 && lastAvg > 2) return 'Escalating';

  // Business Hours: check if current hour is in 9-17 range and attack is active
  const currentHour = new Date().getHours();
  if (currentHour >= 9 && currentHour <= 17 && total > 3) return 'Business Hours';

  // Sustained: consistent activity
  if (avg > 1.5) return 'Sustained';

  return 'Idle';
}

function TemporalHeatmap({ attacks }: { attacks: Attack[] }) {
  const hourlyData = useMemo(() => {
    const now = Date.now();
    const hours: number[] = new Array(24).fill(0);
    attacks.forEach(a => {
      const diff = (now - new Date(a.timestamp).getTime()) / (1000 * 60 * 60);
      if (diff >= 0 && diff < 24) {
        hours[23 - Math.floor(diff)]++;
      }
    });
    return hours;
  }, [attacks]);

  const max = Math.max(...hourlyData, 1);

  return (
    <div className="space-y-1.5">
      <div className="text-[9px] text-text-dim uppercase tracking-wider">24-Hour Intensity</div>
      <div className="flex gap-[2px]">
        {hourlyData.map((count, i) => {
          const intensity = count / max;
          let bg = 'bg-[#1e293b]';
          if (count > 0) {
            if (intensity < 0.3) bg = 'bg-[#1e3a5f]';
            else if (intensity < 0.6) bg = 'bg-[#E6864A]';
            else if (intensity < 0.8) bg = 'bg-[#F4A261]';
            else bg = 'bg-[#E63946]';
          }

          return (
            <div
              key={i}
              className={`flex-1 h-3 rounded-[1px] ${bg} transition-colors duration-300 cursor-default`}
              style={{ opacity: count === 0 ? 0.3 : 0.4 + intensity * 0.6 }}
              title={`${23 - i}h ago: ${count} events`}
            />
          );
        })}
      </div>
      <div className="flex justify-between">
        <span className="text-[7px] text-text-dim font-mono">-24h</span>
        <span className="text-[7px] text-text-dim font-mono">now</span>
      </div>
    </div>
  );
}

function PeakHourIndicator({ attacks }: { attacks: Attack[] }) {
  const peakHour = useMemo(() => {
    const now = Date.now();
    const hours: number[] = new Array(24).fill(0);
    attacks.forEach(a => {
      const diff = (now - new Date(a.timestamp).getTime()) / (1000 * 60 * 60);
      if (diff >= 0 && diff < 24) {
        hours[23 - Math.floor(diff)]++;
      }
    });
    const maxIdx = hours.indexOf(Math.max(...hours));
    return { hour: 23 - maxIdx, count: hours[maxIdx] };
  }, [attacks]);

  return (
    <div className="flex items-center justify-between text-[9px]">
      <span className="text-text-dim">Peak Hour</span>
      <span className="font-mono text-text-primary">
        {peakHour.count > 0 ? `${peakHour.hour}:00 UTC (${peakHour.count} events)` : '—'}
      </span>
    </div>
  );
}

interface AttackLifecycleProps {
  attacks: Attack[];
}

export const AttackLifecycle = memo(function AttackLifecycle({ attacks }: AttackLifecycleProps) {
  const [tick, setTick] = useState(0);

  useEffect(() => {
    const interval = setInterval(() => setTick(t => t + 1), 5000);
    return () => clearInterval(interval);
  }, []);

  // Build 10-second bucket history for pattern classification
  const recentHistory = useMemo(() => {
    const now = Date.now();
    const buckets: number[] = [];
    for (let i = 9; i >= 0; i--) {
      const bucketStart = now - (i + 1) * 1000;
      const bucketEnd = now - i * 1000;
      let count = 0;
      attacks.forEach(a => {
        const ts = new Date(a.timestamp).getTime();
        if (ts >= bucketStart && ts < bucketEnd) count++;
      });
      buckets.push(count);
    }
    return buckets;
  }, [attacks, tick]);

  const pattern = classifyPattern(recentHistory);
  const patternStyle = PATTERN_STYLES[pattern];

  const activeCount = useMemo(() => {
    const now = Date.now();
    return attacks.filter(a => now - new Date(a.timestamp).getTime() < 30000).length;
  }, [attacks, tick]);

  return (
    <div className="p-4 space-y-4">
      {/* Pattern Classification */}
      <div className="flex items-center justify-between">
        <div className="text-[10px] text-text-dim uppercase tracking-wider">Attack Pattern</div>
        <div className={`px-2.5 py-1 rounded-lg border text-[9px] font-bold ${patternStyle.bg} ${patternStyle.border} ${patternStyle.text}`}>
          <span className="mr-1">{patternStyle.icon}</span>
          {pattern}
        </div>
      </div>

      {/* Pattern Description */}
      <div className="text-[10px] text-text-dim/70 -mt-2">{patternStyle.desc}</div>

      {/* Active Threats */}
      <div className="flex items-center justify-between text-[10px]">
        <span className="text-text-dim">Active (30s)</span>
        <span className="font-mono font-bold text-text-primary text-[13px]">{activeCount}</span>
      </div>

      {/* Temporal Heatmap */}
      <TemporalHeatmap attacks={attacks} />

      {/* Peak Hour */}
      <PeakHourIndicator attacks={attacks} />

      {/* Micro Regional Sparklines */}
      <div className="space-y-1.5">
        <div className="text-[9px] text-text-dim uppercase tracking-wider">Regional Activity</div>
        {attacks.length === 0 ? (
          <div className="text-[9px] text-text-dim/60">No data</div>
        ) : (
          (() => {
            const regionCounts: Record<string, number> = {};
            attacks.forEach(a => {
              const c = a.source?.country || '??';
              regionCounts[c] = (regionCounts[c] || 0) + 1;
            });
            return Object.entries(regionCounts)
              .sort((a, b) => b[1] - a[1])
              .slice(0, 4)
              .map(([country, count]) => (
                <div key={country} className="flex items-center gap-2">
                  <span className="text-[9px] text-text-dim w-6 text-right font-mono">{country}</span>
                  <div className="flex-1 h-[3px] bg-white/5 rounded-full overflow-hidden">
                    <div
                      className="h-full rounded-full transition-[width] duration-500"
                      style={{
                        width: `${Math.min((count / attacks.length) * 100, 100)}%`,
                        backgroundColor: count > 10 ? '#EF4444' : count > 5 ? '#F59E0B' : '#60A5FA',
                      }}
                    />
                  </div>
                  <span className="text-[9px] font-mono text-text-primary w-4 text-right">{count}</span>
                </div>
              ));
          })()
        )}
      </div>
    </div>
  );
});
