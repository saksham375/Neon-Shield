'use client';

import { memo, useMemo } from 'react';
import { Attack, useAttackStore } from '@/store/useAttackStore';

interface AxisData {
  label: string;
  shortLabel: string;
  value: number;
  color: string;
  key: string;
}

const ATTACK_KEYS = ['udp_flood', 'syn_flood', 'http_flood', 'unknown'] as const;
const AXIS_CONFIG = [
  { key: 'udp_flood', label: 'UDP Flood', shortLabel: 'UDP', color: '#F4A261' },
  { key: 'syn_flood', label: 'SYN Flood', shortLabel: 'SYN', color: '#E6864A' },
  { key: 'http_flood', label: 'HTTP Flood', shortLabel: 'HTTP', color: '#E63946' },
  { key: 'unknown', label: 'Unknown', shortLabel: 'UNK', color: '#4A9EFF' },
];

interface AttackSignatureProps {
  attacks: Attack[];
}

export const AttackSignature = memo(function AttackSignature({ attacks }: AttackSignatureProps) {
  const selectedAttackId = useAttackStore((s) => s.selectedAttackId);

  const axisData = useMemo<AxisData[]>(() => {
    const total = attacks.length || 1;
    const counts: Record<string, number> = { udp_flood: 0, syn_flood: 0, http_flood: 0, unknown: 0 };

    attacks.forEach(a => {
      counts[a.type] = (counts[a.type] || 0) + 1;
    });

    return AXIS_CONFIG.map(c => ({
      ...c,
      value: counts[c.key] / total,
    }));
  }, [attacks]);

  // Concentration score: how dominant is the leading protocol (0=uniform, 1=single vector)
  const concentrationScore = useMemo(() => {
    if (attacks.length === 0) return 0;
    const values = axisData.map(a => a.value);
    const maxVal = Math.max(...values);
    // Shannon entropy normalized to 0-1
    const total = values.reduce((s, v) => s + v, 0) || 1;
    const probs = values.map(v => v / total);
    const entropy = -probs.reduce((s, p) => s + (p > 0 ? p * Math.log2(p) : 0), 0);
    const maxEntropy = Math.log2(values.length);
    const normalizedEntropy = maxEntropy > 0 ? entropy / maxEntropy : 0;
    return 1 - normalizedEntropy; // 1 = single vector, 0 = uniform
  }, [axisData, attacks]);

  // Find the dominant vector
  const dominantVector = useMemo(() => {
    return [...axisData].sort((a, b) => b.value - a.value)[0];
  }, [axisData]);

  // Get selected attack's individual contribution
  const selectedAttack = useMemo(() => {
    if (!selectedAttackId) return null;
    return attacks.find(a => a.id === selectedAttackId) || null;
  }, [attacks, selectedAttackId]);

  if (attacks.length === 0) {
    return (
      <div className="h-full w-full flex items-center justify-center text-[10px] font-mono text-text-dim uppercase tracking-widest">
        Awaiting signature data
      </div>
    );
  }

  const size = 130;
  const center = size / 2;
  const radius = size / 2 - 18;
  const n = axisData.length;

  // Data polygon points
  const dataPoints = axisData.map((axis, i) => {
    const angle = (Math.PI * 2 * i) / n - Math.PI / 2;
    const r = radius * Math.min(axis.value, 1);
    return {
      x: center + r * Math.cos(angle),
      y: center + r * Math.sin(angle),
      angle,
      px: center + radius * Math.cos(angle),
      py: center + radius * Math.sin(angle),
    };
  });

  // Grid levels
  const gridLevels = [0.25, 0.5, 0.75, 1.0];

  // Polygon path
  const polygonPath = dataPoints
    .map((p, i) => `${i === 0 ? 'M' : 'L'} ${p.x} ${p.y}`)
    .join(' ') + ' Z';

  // Selected attack individual dot
  let selectedDot = null;
  if (selectedAttack) {
    const typeIndex = ATTACK_KEYS.indexOf(selectedAttack.type as typeof ATTACK_KEYS[number]);
    if (typeIndex >= 0) {
      const angle = (Math.PI * 2 * typeIndex) / n - Math.PI / 2;
      const r = radius * 0.85; // Slightly inside the polygon
      selectedDot = {
        x: center + r * Math.cos(angle),
        y: center + r * Math.sin(angle),
      };
    }
  }

  // Concentration indicator
  const concentrationLabel = concentrationScore > 0.6 ? 'Spiky' : concentrationScore > 0.3 ? 'Mixed' : 'Uniform';
  const concentrationColor = concentrationScore > 0.6 ? '#EF4444' : concentrationScore > 0.3 ? '#F59E0B' : '#34D399';

  return (
    <div className="flex flex-col items-center gap-2">
      <svg width={size} height={size} className="overflow-visible">
        {/* Grid circles */}
        {gridLevels.map((level, i) => (
          <circle
            key={i}
            cx={center}
            cy={center}
            r={radius * level}
            fill="none"
            stroke="rgba(255,255,255,0.06)"
            strokeWidth="0.5"
          />
        ))}

        {/* Axis lines */}
        {dataPoints.map((p, i) => (
          <line
            key={i}
            x1={center}
            y1={center}
            x2={p.px}
            y2={p.py}
            stroke="rgba(255,255,255,0.08)"
            strokeWidth="0.5"
          />
        ))}

        {/* Data polygon - filled */}
        <path
          d={polygonPath}
          fill={dominantVector.color}
          fillOpacity={0.12}
          stroke="none"
        />

        {/* Data polygon - stroke */}
        <path
          d={polygonPath}
          fill="none"
          stroke={dominantVector.color}
          strokeWidth="1.5"
          strokeLinejoin="round"
        />

        {/* Data points + labels */}
        {dataPoints.map((p, i) => (
          <g key={i}>
            <circle
              cx={p.x}
              cy={p.y}
              r="3"
              fill={axisData[i].color}
              stroke="#0a0a0f"
              strokeWidth="1"
            />
            <text
              x={p.px + (Math.cos(p.angle) > 0 ? 6 : -6)}
              y={p.py + (Math.sin(p.angle) > 0 ? 12 : -6)}
              textAnchor={Math.cos(p.angle) > 0 ? 'start' : 'end'}
              className="fill-text-dim text-[7px] font-mono"
            >
              {axisData[i].shortLabel}
            </text>
            <text
              x={p.px + (Math.cos(p.angle) > 0 ? 6 : -6)}
              y={p.py + (Math.sin(p.angle) > 0 ? 20 : -14)}
              textAnchor={Math.cos(p.angle) > 0 ? 'start' : 'end'}
              className="fill-text-primary text-[7px] font-mono font-semibold"
            >
              {Math.round(axisData[i].value * 100)}%
            </text>
          </g>
        ))}

        {/* Selected attack individual dot */}
        {selectedDot && (
          <g>
            <circle cx={selectedDot.x} cy={selectedDot.y} r="5" fill="none" stroke="#fff" strokeWidth="1.5" opacity={0.8} />
            <circle cx={selectedDot.x} cy={selectedDot.y} r="2" fill="#fff" />
          </g>
        )}
      </svg>

      {/* Concentration Score */}
      <div className="flex items-center gap-2 text-[9px]">
        <span className="text-text-dim">Signature:</span>
        <span className="font-mono font-bold" style={{ color: concentrationColor }}>
          {concentrationLabel}
        </span>
        <span className="text-text-dim">
          ({Math.round(concentrationScore * 100)}%)
        </span>
      </div>

      {/* Dominant Vector Callout */}
      {dominantVector.value > 0.3 && (
        <div className="flex items-center gap-1.5 text-[9px]">
          <span className="text-text-dim">Dominant:</span>
          <span className="font-mono font-semibold" style={{ color: dominantVector.color }}>
            {dominantVector.label}
          </span>
        </div>
      )}
    </div>
  );
});
