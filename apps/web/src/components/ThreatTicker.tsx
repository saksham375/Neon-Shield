'use client';

import { useAttackStore } from '@/store/useAttackStore';

export function ThreatTicker() {
  const attacks = useAttackStore((state) => state.attacks);

  const formatted = attacks.slice(-20).map((a) => ({
    src: a.source.country,
    tgt: a.target.country,
    vol: a.volume,
    status: a.confidence > 0.9 ? 'CRITICAL' : a.confidence > 0.7 ? 'WARNING' : 'INFO',
    color: a.confidence > 0.9 ? 'text-critical' : a.confidence > 0.7 ? 'text-warning' : 'text-slate-500',
  }));

  if (formatted.length === 0) {
    return <div className="h-6 bg-void border-t border-border" />;
  }

  return (
    <div className="h-6 bg-[#0B0E14] border-t border-border overflow-hidden relative">
      <div className="ticker-scroll flex items-center gap-12 whitespace-nowrap h-full">
        {[...formatted, ...formatted].map((item, i) => (
          <div key={i} className="flex items-center gap-2 text-[9px] font-mono text-slate-500">
            <span className="text-accent font-bold">{item.src}</span>
            <span className="opacity-50">→</span>
            <span className="text-slate-200 font-bold">{item.tgt}</span>
            <span className="opacity-30">│</span>
            <span>{item.vol.toLocaleString()} RPS</span>
            <span className="opacity-30">│</span>
            <span className={`${item.color} font-bold`}>{item.status}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
