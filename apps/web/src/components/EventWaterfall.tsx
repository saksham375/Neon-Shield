'use client';

import { memo, useMemo, useRef, useEffect } from 'react';
import { Attack, useAttackStore } from '@/store/useAttackStore';

const ATTACK_COLORS: Record<string, string> = {
  udp_flood: '#F4A261',
  syn_flood: '#E6864A',
  http_flood: '#E63946',
  unknown: '#4A9EFF',
};

const ATTACK_SHORT: Record<string, string> = {
  udp_flood: 'UDP',
  syn_flood: 'SYN',
  http_flood: 'HTTP',
  unknown: 'UNK',
};

interface WaterfallRowProps {
  attack: Attack;
  isNew: boolean;
  isSelected: boolean;
  onSelect: (id: string) => void;
}

const WaterfallRow = memo(function WaterfallRow({ attack, isNew, isSelected, onSelect }: WaterfallRowProps) {
  const ts = typeof attack.timestamp === 'number'
    ? attack.timestamp > 1e12 ? attack.timestamp / 1000 : attack.timestamp
    : new Date(attack.timestamp).getTime() / 1000;
  const time = new Date(ts * 1000).toLocaleTimeString('en-US', { hour12: false, hour: '2-digit', minute: '2-digit', second: '2-digit' });

  const color = ATTACK_COLORS[attack.type] || ATTACK_COLORS.unknown;
  const typeLabel = ATTACK_SHORT[attack.type] || 'UNK';
  const srcCountry = attack.source?.country || '??';
  const tgtCountry = attack.target?.country || '??';
  const vol = attack.volume?.toLocaleString() || '0';

  return (
    <div
      className={`flex items-center gap-1.5 py-0.5 px-1 font-mono text-[8px] leading-tight border-b border-border/20 cursor-pointer transition-colors duration-150 ${isNew ? 'animate-data-slam' : ''}`}
      style={{
        backgroundColor: isSelected ? 'rgba(230, 57, 70, 0.12)' : undefined,
        borderLeft: isSelected ? '2px solid #E63946' : '2px solid transparent',
      }}
      onClick={() => onSelect(attack.id)}
    >
      <span className="text-text-dim w-[52px] shrink-0">{time}</span>
      <span className="text-[#4A9EFF] w-[22px] shrink-0 uppercase">{srcCountry}</span>
      <span className="text-text-dim shrink-0">→</span>
      <span className="text-text-secondary w-[22px] shrink-0 uppercase">{tgtCountry}</span>
      <span className="shrink-0 px-1 py-px rounded-sm text-[7px] font-bold" style={{ color, backgroundColor: `${color}15` }}>
        {typeLabel}
      </span>
      <span className="text-text-dim text-right flex-1">{vol}</span>
    </div>
  );
});

interface EventWaterfallProps {
  attacks: Attack[];
}

export const EventWaterfall = memo(function EventWaterfall({ attacks }: EventWaterfallProps) {
  const scrollRef = useRef<HTMLDivElement>(null);
  const prevCountRef = useRef(0);
  const selectedAttackId = useAttackStore((s) => s.selectedAttackId);
  const selectAttack = useAttackStore((s) => s.selectAttack);

  const recentAttacks = useMemo(() => {
    return attacks.slice(-20).reverse();
  }, [attacks]);

  useEffect(() => {
    if (scrollRef.current && attacks.length > prevCountRef.current) {
      scrollRef.current.scrollTop = 0;
    }
    prevCountRef.current = attacks.length;
  }, [attacks.length]);

  return (
    <div className="h-full flex flex-col">
      <div className="system-id mb-2">R3 // EVENT_FEED</div>

      <div
        ref={scrollRef}
        className="flex-1 overflow-y-auto overflow-x-hidden border border-border/30 rounded-sm bg-[#0B0E14]/50"
      >
        {recentAttacks.length === 0 ? (
          <div className="h-full flex items-center justify-center text-[10px] font-mono text-text-dim uppercase tracking-widest">
            Awaiting events
          </div>
        ) : (
          recentAttacks.map((attack, i) => (
            <WaterfallRow
              key={attack.id}
              attack={attack}
              isNew={i === 0 && attacks.length > prevCountRef.current}
              isSelected={selectedAttackId === attack.id}
              onSelect={selectAttack}
            />
          ))
        )}
      </div>

      <div className="flex items-center justify-between mt-1.5 text-[7px] font-mono text-text-dim">
        <span>LAST {recentAttacks.length} EVENTS</span>
        <span className="text-accent">{attacks.length} TOTAL</span>
      </div>
    </div>
  );
});
