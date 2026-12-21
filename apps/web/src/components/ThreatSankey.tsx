'use client';

import { memo } from 'react';
import { Attack, useAttackStore } from '@/store/useAttackStore';

const ATTACK_COLORS: Record<string, string> = {
  http_flood: '#E63946',
  udp_flood: '#F4A261',
  syn_flood: '#E6864A',
  unknown: '#4A9EFF',
};

interface ThreatSankeyProps {
  attacks: Attack[];
}

export const ThreatSankey = memo(function ThreatSankey({ attacks }: ThreatSankeyProps) {

  const W = 280;
  const H = 200;
  const MARGIN_L = 50;
  const MARGIN_R = 50;
  const CENTER_X = W / 2;
  const START_X = MARGIN_L;
  const END_X = W - MARGIN_R;

  if (attacks.length === 0) {
    return (
      <div className="h-full w-full flex items-center justify-center text-[10px] font-mono text-text-dim uppercase tracking-widest">
        Insufficient data
      </div>
    );
  }

  const recentAttacks = attacks.slice(-5);

  return (
    <div className="h-full w-full relative bg-[#0B0E14]/50 rounded-sm">
      <svg width={W} height={H} className="overflow-visible">
        {recentAttacks.map((attack, i) => {
          const ySource = (H / (recentAttacks.length + 1)) * (i + 1);
          const yTarget = (H / (recentAttacks.length + 1)) * (recentAttacks.length - i);
          const yMid = (ySource + yTarget) / 2;

          const pathData = `M ${START_X} ${ySource} C ${CENTER_X} ${ySource}, ${CENTER_X} ${yTarget}, ${END_X} ${yTarget}`;
          const color = ATTACK_COLORS[attack.type] || ATTACK_COLORS.unknown;

          return (
            <g key={attack.id}>
              <path
                d={pathData}
                stroke={color}
                strokeWidth="1.5"
                fill="none"
                className="opacity-30 transition-opacity duration-500 cursor-pointer hover:opacity-70"
                onClick={() => useAttackStore.getState().selectAttack(attack.id)}
              />

              <circle cx={START_X} cy={ySource} r="2" fill="#4A9EFF" />
              <text
                x={START_X - 8}
                y={ySource + 3}
                textAnchor="end"
                className="fill-[#475569] text-[7px] font-mono uppercase"
              >
                {attack.source?.country || '??'}
              </text>

              <text
                x={CENTER_X}
                y={yMid + 3}
                textAnchor="middle"
                className="fill-[#475569] text-[8px] font-mono uppercase tracking-tighter"
              >
                {attack.type?.replace('_', ' ')}
              </text>

              <circle cx={END_X} cy={yTarget} r="2" fill={color} />
              <text
                x={END_X + 8}
                y={yTarget + 3}
                textAnchor="start"
                className="fill-[#475569] text-[7px] font-mono uppercase"
              >
                {attack.target?.country || '??'}
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
});
