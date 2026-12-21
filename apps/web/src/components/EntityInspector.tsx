'use client';

import { memo, useState, useMemo } from 'react';
import { useAttackStore } from '@/store/useAttackStore';
import { ClassificationReasoning } from './ClassificationReasoning';

const ATTACK_LABELS: Record<string, string> = {
  udp_flood: 'UDP Flood',
  syn_flood: 'SYN Flood',
  http_flood: 'HTTP Flood',
  unknown: 'Unknown',
};

const ATTACK_COLORS: Record<string, string> = {
  udp_flood: '#FBBF24',
  syn_flood: '#FB923C',
  http_flood: '#F87171',
  unknown: '#60A5FA',
};

function getConfidenceColor(c: number): string {
  if (c > 0.8) return '#F87171';
  if (c > 0.5) return '#FBBF24';
  return '#34D399';
}

function formatTimeAgo(ts: string): string {
  const diff = (Date.now() - new Date(ts).getTime()) / 1000;
  if (diff < 60) return `${Math.floor(diff)}s ago`;
  if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
  return `${Math.floor(diff / 86400)}d ago`;
}

function formatDuration(firstTs: string, lastTs: string): string {
  const diff = (new Date(lastTs).getTime() - new Date(firstTs).getTime()) / 1000;
  if (diff < 60) return `${Math.floor(diff)}s`;
  if (diff < 3600) return `${Math.floor(diff / 60)}m ${Math.floor(diff % 60)}s`;
  return `${Math.floor(diff / 3600)}h ${Math.floor((diff % 3600) / 60)}m`;
}

function CircularGauge({ confidence }: { confidence: number }) {
  const color = getConfidenceColor(confidence);
  const pct = Math.round(confidence * 100);
  const r = 28;
  const circ = 2 * Math.PI * r;
  const offset = circ * (1 - confidence);

  return (
    <div className="flex flex-col items-center">
      <svg width="72" height="72" viewBox="0 0 72 72" style={{ filter: `drop-shadow(0 0 8px ${color}30)` }}>
        <circle cx="36" cy="36" r={r} fill="none" stroke="rgba(255,255,255,0.06)" strokeWidth="4" />
        <circle
          cx="36" cy="36" r={r}
          fill="none"
          stroke={color}
          strokeWidth="4"
          strokeLinecap="round"
          strokeDasharray={circ}
          strokeDashoffset={offset}
          transform="rotate(-90 36 36)"
          style={{ transition: 'stroke-dashoffset 0.6s ease, stroke 0.3s ease' }}
        />
        <text x="36" y="33" textAnchor="middle" fill={color} fontSize="14" fontFamily="JetBrains Mono" fontWeight="700">
          {pct}
        </text>
        <text x="36" y="44" textAnchor="middle" fill="#64748B" fontSize="7" fontFamily="Inter">
          Malicious
        </text>
      </svg>
    </div>
  );
}

function MiniSparkline({ data, color }: { data: number[]; color: string }) {
  if (data.length < 2) return null;
  const max = Math.max(...data, 1);
  const w = 100;
  const h = 20;
  const step = w / (data.length - 1);
  const points = data.map((v, i) => `${i * step},${h - (v / max) * h}`).join(' ');

  return (
    <svg width={w} height={h} className="shrink-0">
      <polyline fill="none" stroke={color} strokeWidth="1.5" points={points} opacity={0.5} />
    </svg>
  );
}

function InfoRow({ label, value, color }: { label: string; value: string; color?: string }) {
  return (
    <div className="flex items-center justify-between py-1">
      <span className="text-[11px] text-text-dim">{label}</span>
      <span
        className="text-[11px] font-mono text-text-primary text-right max-w-[180px] truncate"
        style={color ? { color } : undefined}
      >
        {value}
      </span>
    </div>
  );
}

export const EntityInspector = memo(function EntityInspector() {
  const selectedAttackId = useAttackStore((s) => s.selectedAttackId);
  const attacks = useAttackStore((s) => s.attacks);
  const selectAttack = useAttackStore((s) => s.selectAttack);
  const [blacklisted, setBlacklisted] = useState(false);
  const [blacklistAnim, setBlacklistAnim] = useState(false);

  const attack = selectedAttackId
    ? attacks.find((a) => a.id === selectedAttackId)
    : null;

  const temporalData = useMemo(() => {
    if (!attack) return null;
    const srcIp = attack.source.ip || attack.source.ipHash;
    const sameSource = attacks.filter(
      (a) => (a.source.ip || a.source.ipHash) === srcIp
    ).sort((a, b) => new Date(a.timestamp).getTime() - new Date(b.timestamp).getTime());

    if (sameSource.length < 2) {
      return { firstSeen: formatTimeAgo(attack.timestamp), duration: '—' };
    }

    return {
      firstSeen: formatTimeAgo(sameSource[0].timestamp),
      duration: formatDuration(sameSource[0].timestamp, sameSource[sameSource.length - 1].timestamp),
    };
  }, [attack, attacks]);

  const handleBlacklist = () => {
    if (blacklisted) return;
    setBlacklistAnim(true);
    setTimeout(() => {
      setBlacklisted(true);
      setBlacklistAnim(false);
    }, 1200);
  };

  if (!attack) {
    return (
      <div className="h-full flex flex-col p-5">
        <div className="text-[13px] font-semibold text-text-primary mb-2">Target Inspector</div>
        <div className="flex-1 flex items-center justify-center">
          <div className="text-center">
            <div className="text-[12px] text-text-dim mb-2">
              No target selected
            </div>
            <div className="text-[11px] text-text-dim/60">
              Click a ray on the globe or a row in the Event Feed
            </div>
          </div>
        </div>
      </div>
    );
  }

  const color = getConfidenceColor(attack.confidence);

  return (
    <div className="h-full flex flex-col overflow-y-auto">
      {/* Header */}
      <div className="p-5 pb-3 border-b border-white/[0.06] flex items-center justify-between shrink-0">
        <div className="text-[13px] font-semibold text-text-primary">Target Inspector</div>
        <button
          onClick={() => selectAttack(null)}
          className="text-text-dim hover:text-text-primary text-sm w-6 h-6 flex items-center justify-center rounded-full hover:bg-white/5 transition-colors"
        >
          ✕
        </button>
      </div>

      {/* Circular Gauge + Temporal */}
      <div className="p-5 border-b border-white/[0.06] shrink-0">
        <div className="flex items-center gap-4">
          <CircularGauge confidence={attack.confidence} />
          <div className="flex-1 space-y-2">
            <div>
              <div className="text-[10px] text-text-dim mb-0.5">First seen</div>
              <div className="text-[12px] font-mono text-text-primary">{temporalData?.firstSeen || '—'}</div>
            </div>
            <div>
              <div className="text-[10px] text-text-dim mb-0.5">Duration</div>
              <div className="text-[12px] font-mono text-text-primary">{temporalData?.duration || '—'}</div>
            </div>
          </div>
        </div>
        {attack.ppsHistory && attack.ppsHistory.length > 1 && (
          <div className="mt-3 flex items-center gap-2">
            <span className="text-[10px] text-text-dim">Volume</span>
            <MiniSparkline data={attack.ppsHistory} color={color} />
          </div>
        )}
      </div>

      {/* Source */}
      <div className="p-5 border-b border-white/[0.06] shrink-0">
        <div className="text-[11px] font-semibold text-text-dim uppercase tracking-wider mb-2">Source</div>
        <div className="space-y-0">
          <InfoRow label="IP Hash" value={attack.source.ipHash || '—'} />
          <InfoRow label="ASN" value={attack.source.asn || '—'} />
          <InfoRow label="ISP" value={attack.source.isp || '—'} />
          <InfoRow label="Country" value={attack.source.country} />
          <InfoRow label="City" value={attack.source.city || '—'} />
        </div>
      </div>

      {/* Target */}
      <div className="p-5 border-b border-white/[0.06] shrink-0">
        <div className="text-[11px] font-semibold text-text-dim uppercase tracking-wider mb-2">Target</div>
        <div className="space-y-0">
          <InfoRow label="Country" value={attack.target.country} />
          <InfoRow label="City" value={attack.target.city || '—'} />
          <InfoRow label="Coords" value={`${attack.target.lat.toFixed(2)}°, ${attack.target.lng.toFixed(2)}°`} />
        </div>
      </div>

      {/* Attack Vector */}
      <div className="p-5 border-b border-white/[0.06] shrink-0">
        <div className="text-[11px] font-semibold text-text-dim uppercase tracking-wider mb-2">Attack Vector</div>
        <div className="space-y-0">
          <InfoRow label="Type" value={ATTACK_LABELS[attack.type] || attack.type} color={ATTACK_COLORS[attack.type]} />
          <InfoRow label="Confidence" value={`${(attack.confidence * 100).toFixed(1)}%`} />
          <InfoRow label="Volume" value={`${attack.volume.toLocaleString()} rps`} />
          <InfoRow label="Protocol" value={attack.protocol || '—'} />
          {attack.thresholdUsed && (
            <InfoRow label="Threshold" value={`${(attack.thresholdUsed * 100).toFixed(0)}% (adaptive)`} />
          )}
        </div>
      </div>

      {/* Classification Reasoning (NEW) */}
      {attack.explanationText && (
        <div className="p-5 border-b border-white/[0.06] shrink-0">
          <ClassificationReasoning attack={attack} />
        </div>
      )}

      {/* Blacklist IP */}
      <div className="p-5 shrink-0">
        {blacklistAnim ? (
          <div className="text-[11px] font-mono text-accent animate-fade-slide">
            Blacklisting {attack.source.ipHash?.slice(0, 8)}...
            <span className="inline-block w-1.5 h-3 bg-accent ml-1 animate-pulse" />
          </div>
        ) : blacklisted ? (
          <div className="text-[11px] font-mono text-critical animate-fade-slide">
            Blacklisted ✓
          </div>
        ) : (
          <button
            onClick={handleBlacklist}
            className="w-full py-2 px-4 text-[11px] font-semibold rounded-xl border border-white/10 text-text-dim hover:text-critical hover:border-critical/30 hover:bg-critical/5 transition-all"
          >
            Blacklist IP
          </button>
        )}
      </div>
    </div>
  );
});
