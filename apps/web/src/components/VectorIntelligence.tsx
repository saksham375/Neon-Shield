'use client';

import { memo, useMemo } from 'react';
import { Attack, useAttackStore } from '@/store/useAttackStore';

const ATTACK_COLORS: Record<string, string> = {
  http_flood: '#E63946',
  udp_flood: '#F4A261',
  syn_flood: '#E6864A',
  unknown: '#4A9EFF',
};

const VECTOR_LABELS: Record<string, string> = {
  udp_flood: 'DNS Amp',
  syn_flood: 'SYN Handshake',
  http_flood: 'HTTP GET/POST',
  unknown: 'Unknown',
};

interface FlowData {
  key: string;
  sourceCountry: string;
  targetCountry: string;
  attackType: string;
  count: number;
  totalVolume: number;
  confidence: number;
  attackIds: string[];
}

interface VectorIntelligenceProps {
  attacks: Attack[];
}

export const VectorIntelligence = memo(function VectorIntelligence({ attacks }: VectorIntelligenceProps) {
  const selectAttack = useAttackStore((s) => s.selectAttack);
  const setFilteredAttackType = useAttackStore((s) => s.setFilteredAttackType);
  const filteredAttackType = useAttackStore((s) => s.filteredAttackType);

  const W = 280;
  const H = 220;
  const MARGIN_L = 44;
  const MARGIN_R = 44;
  const START_X = MARGIN_L;
  const END_X = W - MARGIN_R;

  // Aggregate attacks into flows
  const flows = useMemo<FlowData[]>(() => {
    const flowMap = new Map<string, FlowData>();

    attacks.forEach(a => {
      const src = a.source?.country || '??';
      const tgt = a.target?.country || '??';
      const key = `${src}-${tgt}-${a.type}`;

      if (!flowMap.has(key)) {
        flowMap.set(key, {
          key,
          sourceCountry: src,
          targetCountry: tgt,
          attackType: a.type,
          count: 0,
          totalVolume: 0,
          confidence: 0,
          attackIds: [],
        });
      }

      const flow = flowMap.get(key)!;
      flow.count += 1;
      flow.totalVolume += a.volume;
      flow.confidence += a.confidence;
      flow.attackIds.push(a.id);
    });

    return Array.from(flowMap.values())
      .map(f => ({ ...f, confidence: f.confidence / f.count }))
      .sort((a, b) => b.totalVolume - a.totalVolume)
      .slice(0, 6);
  }, [attacks]);

  // Compute max volume for width scaling
  const maxVolume = useMemo(() => Math.max(...flows.map(f => f.totalVolume), 1), [flows]);

  if (flows.length === 0) {
    return (
      <div className="h-full w-full flex items-center justify-center text-[10px] font-mono text-text-dim uppercase tracking-widest">
        Awaiting threat vectors
      </div>
    );
  }

  return (
    <div className="h-full w-full relative">
      <svg width={W} height={H} className="overflow-visible">
        <defs>
          {/* Tapered beam gradients per attack type */}
          {Object.entries(ATTACK_COLORS).map(([type, color]) => (
            <linearGradient key={`grad-${type}`} id={`flow-grad-${type}`} x1="0" y1="0" x2="1" y2="0">
              <stop offset="0%" stopColor={color} stopOpacity="0.2" />
              <stop offset="40%" stopColor={color} stopOpacity="0.6" />
              <stop offset="100%" stopColor={color} stopOpacity="0.9" />
            </linearGradient>
          ))}
          {/* Glow filter */}
          <filter id="flow-glow" x="-20%" y="-20%" width="140%" height="140%">
            <feGaussianBlur stdDeviation="2" result="blur" />
            <feMerge>
              <feMergeNode in="blur" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
        </defs>

        {flows.map((flow, i) => {
          const ySource = (H / (flows.length + 1)) * (i + 1);
          const yTarget = (H / (flows.length + 1)) * (flows.length - i);
          const yMid = (ySource + yTarget) / 2;

          const color = ATTACK_COLORS[flow.attackType] || ATTACK_COLORS.unknown;
          const isFiltered = filteredAttackType !== null && filteredAttackType !== flow.attackType;
          const isHighlighted = filteredAttackType === flow.attackType;

          // Volume-proportional stroke width (1.5 to 5)
          const strokeWidth = 1.5 + (flow.totalVolume / maxVolume) * 3.5;
          const opacity = isFiltered ? 0.08 : isHighlighted ? 1.0 : 0.5;

          const pathData = `M ${START_X} ${ySource} C ${START_X + 60} ${ySource}, ${END_X - 60} ${yTarget}, ${END_X} ${yTarget}`;

          return (
            <g key={flow.key} style={{ transition: 'opacity 0.3s ease' }} opacity={opacity}>
              {/* Glow layer */}
              {isHighlighted && (
                <path
                  d={pathData}
                  stroke={color}
                  strokeWidth={strokeWidth + 2}
                  fill="none"
                  opacity={0.2}
                  filter="url(#flow-glow)"
                />
              )}

              {/* Main beam (tapered via gradient) */}
              <path
                d={pathData}
                stroke={`url(#flow-grad-${flow.attackType})`}
                strokeWidth={strokeWidth}
                fill="none"
                strokeLinecap="round"
                className="cursor-pointer transition-opacity duration-200"
                style={{ opacity: isFiltered ? 0.3 : 0.8 }}
                onClick={() => {
                  setFilteredAttackType(flow.attackType);
                  if (flow.attackIds.length > 0) {
                    selectAttack(flow.attackIds[0]);
                  }
                }}
              />

              {/* Source dot */}
              <circle
                cx={START_X}
                cy={ySource}
                r={isHighlighted ? 3.5 : 2.5}
                fill="#4A9EFF"
                stroke={isHighlighted ? '#fff' : 'none'}
                strokeWidth={isHighlighted ? 1 : 0}
              />

              {/* Source label */}
              <text
                x={START_X - 6}
                y={ySource + 3}
                textAnchor="end"
                className={`text-[7px] font-mono uppercase ${isHighlighted ? 'fill-white' : 'fill-[#475569]'}`}
              >
                {flow.sourceCountry}
              </text>

              {/* Flow label at midpoint */}
              <text
                x={W / 2}
                y={yMid - 4}
                textAnchor="middle"
                className={`text-[7px] font-mono uppercase tracking-tighter ${isHighlighted ? 'fill-white' : 'fill-[#475569]'}`}
              >
                {VECTOR_LABELS[flow.attackType] || flow.attackType}
              </text>
              <text
                x={W / 2}
                y={yMid + 5}
                textAnchor="middle"
                className={`text-[6px] font-mono ${isHighlighted ? 'fill-white/70' : 'fill-[#475569]/70'}`}
              >
                {flow.count}x · {Math.round(flow.totalVolume / 1000)}k vol
              </text>

              {/* Target dot */}
              <circle
                cx={END_X}
                cy={yTarget}
                r={isHighlighted ? 3.5 : 2.5}
                fill={color}
                stroke={isHighlighted ? '#fff' : 'none'}
                strokeWidth={isHighlighted ? 1 : 0}
              />

              {/* Target label */}
              <text
                x={END_X + 6}
                y={yTarget + 3}
                textAnchor="start"
                className={`text-[7px] font-mono uppercase ${isHighlighted ? 'fill-white' : 'fill-[#475569]'}`}
              >
                {flow.targetCountry}
              </text>
            </g>
          );
        })}

        {/* Filter indicator */}
        {filteredAttackType && (
          <g>
            <rect x={W / 2 - 50} y={H - 16} width={100} height={14} rx={3} fill="rgba(96,165,250,0.15)" stroke="rgba(96,165,250,0.3)" strokeWidth={0.5} />
            <text x={W / 2} y={H - 7} textAnchor="middle" className="fill-accent text-[7px] font-semibold">
              Filtered: {VECTOR_LABELS[filteredAttackType] || filteredAttackType}
            </text>
          </g>
        )}
      </svg>
    </div>
  );
});
