'use client';

import { memo, useMemo } from 'react';
import { Attack } from '@/store/useAttackStore';

interface ProtocolRadarProps {
  attacks: Attack[];
}

interface AxisData {
  label: string;
  value: number;
  color: string;
}

const AXIS_COLORS: Record<string, string> = {
  udp: '#F4A261',
  syn: '#E6864A',
  http: '#E63946',
  unknown: '#4A9EFF',
};

export const ProtocolRadar = memo(function ProtocolRadar({ attacks }: ProtocolRadarProps) {
  // Calculate protocol distribution
  const axisData = useMemo<AxisData[]>(() => {
    const total = attacks.length || 1;
    const counts = { udp: 0, syn: 0, http: 0, unknown: 0 };

    attacks.forEach((a) => {
      if (a.type === 'udp_flood') counts.udp++;
      else if (a.type === 'syn_flood') counts.syn++;
      else if (a.type === 'http_flood') counts.http++;
      else counts.unknown++;
    });

    return [
      { label: 'UDP', value: counts.udp / total, color: AXIS_COLORS.udp },
      { label: 'SYN', value: counts.syn / total, color: AXIS_COLORS.syn },
      { label: 'HTTP', value: counts.http / total, color: AXIS_COLORS.http },
      { label: 'UNK', value: counts.unknown / total, color: AXIS_COLORS.unknown },
    ];
  }, [attacks]);

  if (attacks.length === 0) {
    return (
      <div className="h-full w-full flex items-center justify-center text-[10px] font-mono text-text-dim uppercase tracking-widest">
        Insufficient data
      </div>
    );
  }

  return (
    <div className="h-full w-full flex flex-col items-center justify-center">
      <RadarChart axes={axisData} size={140} />
    </div>
  );
});

interface RadarChartProps {
  axes: AxisData[];
  size?: number;
}

const RadarChart = memo(function RadarChart({ axes, size = 140 }: RadarChartProps) {
  const center = size / 2;
  const radius = size / 2 - 20;
  const n = axes.length;

  // Generate polygon points for the data
  const dataPoints = useMemo(() => {
    return axes.map((axis, i) => {
      const angle = (Math.PI * 2 * i) / n - Math.PI / 2;
      const r = radius * Math.min(axis.value, 1);
      return {
        x: center + r * Math.cos(angle),
        y: center + r * Math.sin(angle),
        angle,
      };
    });
  }, [axes, radius, center, n]);

  // Generate grid circles
  const gridCircles = [0.25, 0.5, 0.75, 1.0];

  // Generate axis lines and labels
  const axisLines = axes.map((axis, i) => {
    const angle = (Math.PI * 2 * i) / n - Math.PI / 2;
    return {
      x1: center,
      y1: center,
      x2: center + radius * Math.cos(angle),
      y2: center + radius * Math.sin(angle),
      labelX: center + (radius + 15) * Math.cos(angle),
      labelY: center + (radius + 15) * Math.sin(angle),
      color: axis.color,
      label: axis.label,
    };
  });

  // Create polygon path
  const polygonPath = dataPoints
    .map((p, i) => `${i === 0 ? 'M' : 'L'} ${p.x} ${p.y}`)
    .join(' ') + ' Z';

  // Create filled polygon path
  const filledPath = polygonPath;

  return (
    <svg width={size} height={size} className="overflow-visible">
      {/* Grid circles */}
      {gridCircles.map((level, i) => (
        <circle
          key={i}
          cx={center}
          cy={center}
          r={radius * level}
          fill="none"
          stroke="rgba(255,255,255,0.08)"
          strokeWidth="0.5"
        />
      ))}

      {/* Axis lines */}
      {axisLines.map((axis, i) => (
        <g key={i}>
          <line
            x1={axis.x1}
            y1={axis.y1}
            x2={axis.x2}
            y2={axis.y2}
            stroke="rgba(255,255,255,0.1)"
            strokeWidth="0.5"
          />
          <text
            x={axis.labelX}
            y={axis.labelY}
            textAnchor="middle"
            dominantBaseline="middle"
            className="fill-text-dim text-[8px] font-mono"
          >
            {axis.label}
          </text>
        </g>
      ))}

      {/* Data polygon - filled */}
      <path
        d={filledPath}
        fill="rgba(96, 165, 250, 0.15)"
        stroke="none"
      />

      {/* Data polygon - stroke */}
      <path
        d={polygonPath}
        fill="none"
        stroke="#60A5FA"
        strokeWidth="1.5"
        strokeLinejoin="round"
      />

      {/* Data points */}
      {dataPoints.map((point, i) => (
        <circle
          key={i}
          cx={point.x}
          cy={point.y}
          r="3"
          fill={axes[i].color}
          stroke="#0a0a0f"
          strokeWidth="1"
        />
      ))}
    </svg>
  );
});
