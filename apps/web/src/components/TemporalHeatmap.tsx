'use client';

import { useMemo } from 'react';
import { Attack } from '@/store/useAttackStore';

interface TemporalHeatmapProps {
  attacks: Attack[];
}

export function TemporalHeatmap({ attacks }: TemporalHeatmapProps) {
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
    <div className="px-4 py-2 border-b border-border flex items-center gap-3">
      <span className="text-[9px] uppercase tracking-widest text-text-dim font-bold shrink-0">24H</span>
      <div className="flex gap-[2px] flex-1">
        {hourlyData.map((count, i) => {
          const intensity = count / max;
          const bg = count === 0
            ? 'bg-[#1e293b]'
            : intensity < 0.3
              ? 'bg-[#1e293b]'
              : intensity < 0.6
                ? 'bg-[#E6864A]'
                : intensity < 0.8
                  ? 'bg-[#F4A261]'
                  : 'bg-[#E63946]';

          return (
            <div
              key={i}
              className={`flex-1 h-3 rounded-[1px] ${bg} transition-colors duration-300`}
              style={{ opacity: count === 0 ? 0.3 : 0.4 + intensity * 0.6 }}
              title={`${23 - i}h ago: ${count} events`}
            />
          );
        })}
      </div>
      <div className="flex justify-between shrink-0" style={{ width: '100%' }}>
        <span className="text-[7px] text-text-dim font-mono">-24h</span>
        <span className="text-[7px] text-text-dim font-mono">now</span>
      </div>
    </div>
  );
}
