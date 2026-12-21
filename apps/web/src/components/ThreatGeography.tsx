'use client';

import { memo, useMemo } from 'react';
import { Attack, useAttackStore } from '@/store/useAttackStore';
import { getContinent, CONTINENT_LABELS, CONTINENT_COLORS } from '@/lib/continentUtils';

interface ThreatGeographyProps {
  attacks: Attack[];
}

export const ThreatGeography = memo(function ThreatGeography({ attacks }: ThreatGeographyProps) {
  const filteredContinent = useAttackStore((s) => s.filteredContinent);
  const setFilteredContinent = useAttackStore((s) => s.setFilteredContinent);

  const continentData = useMemo(() => {
    const counts: Record<string, number> = {};
    attacks.forEach((a) => {
      const continent = getContinent(a.source?.country || '??');
      counts[continent] = (counts[continent] || 0) + 1;
    });

    const total = attacks.length || 1;
    return Object.entries(counts)
      .sort((a, b) => b[1] - a[1])
      .map(([continent, count]) => ({
        continent,
        label: CONTINENT_LABELS[continent] || continent,
        count,
        pct: Math.round((count / total) * 100),
        color: CONTINENT_COLORS[continent] || CONTINENT_COLORS.OT,
      }));
  }, [attacks]);

  if (attacks.length === 0) {
    return (
      <div className="h-full w-full flex items-center justify-center text-[10px] font-mono text-text-dim uppercase tracking-widest">
        Insufficient data
      </div>
    );
  }

  return (
    <div className="h-full flex flex-col">
      <div className="system-id mb-2">R2 // GEO_DIST</div>

      {/* Stacked bar — clickable segments */}
      <div className="h-3 w-full flex rounded-sm overflow-hidden mb-3">
        {continentData.map((d) => (
          <div
            key={d.continent}
            className="h-full transition-[width,opacity] duration-300 cursor-pointer"
            style={{
              width: `${d.pct}%`,
              backgroundColor: d.color,
              opacity: filteredContinent && filteredContinent !== d.continent ? 0.2 : 1,
            }}
            title={`${d.label}: ${d.count} (${d.pct}%)`}
            onClick={() => setFilteredContinent(d.continent)}
          />
        ))}
      </div>

      {/* Legend rows — clickable */}
      <div className="space-y-1.5 flex-1 overflow-y-auto">
        {continentData.map((d) => {
          const isActive = filteredContinent === d.continent;
          const isDimmed = filteredContinent && !isActive;
          return (
            <div
              key={d.continent}
              className="flex items-center justify-between cursor-pointer transition-opacity duration-200"
              style={{ opacity: isDimmed ? 0.3 : 1 }}
              onClick={() => setFilteredContinent(d.continent)}
            >
              <div className="flex items-center gap-2">
                <div
                  className="w-2 h-2 rounded-sm shrink-0 transition-all duration-200"
                  style={{
                    backgroundColor: d.color,
                    boxShadow: isActive ? `0 0 6px ${d.color}` : 'none',
                  }}
                />
                <span className={`text-[9px] font-mono ${isActive ? 'text-text-primary font-bold' : 'text-text-secondary'}`}>
                  {d.label}
                </span>
              </div>
              <div className="flex items-center gap-2">
                <span className="text-[9px] font-mono text-text-dim">{d.count}</span>
                <span className="text-[8px] font-mono text-text-dim w-7 text-right">{d.pct}%</span>
              </div>
            </div>
          );
        })}
      </div>

      {filteredContinent && (
        <div className="mt-1.5 text-[7px] font-mono text-accent text-center">
          FILTERED: {CONTINENT_LABELS[filteredContinent]} — CLICK TO CLEAR
        </div>
      )}
    </div>
  );
});
