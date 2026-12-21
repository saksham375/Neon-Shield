'use client';

import { memo, useMemo } from 'react';
import { useAttackStore } from '@/store/useAttackStore';

const SERVICE_MAP: Record<number, { name: string; category: string }> = {
  80: { name: 'HTTP', category: 'Web Server' },
  443: { name: 'HTTPS', category: 'Web Server' },
  53: { name: 'DNS', category: 'Domain Resolution' },
  22: { name: 'SSH', category: 'Remote Access' },
  25: { name: 'SMTP', category: 'Email' },
  3306: { name: 'MySQL', category: 'Database' },
  5432: { name: 'PostgreSQL', category: 'Database' },
  6379: { name: 'Redis', category: 'Cache' },
  8080: { name: 'HTTP-Alt', category: 'Web Server' },
  8443: { name: 'HTTPS-Alt', category: 'Web Server' },
};

const CRITICALITY_STYLES: Record<string, { bg: string; border: string; text: string }> = {
  CRITICAL: { bg: 'bg-red-500/15', border: 'border-red-500/30', text: 'text-red-400' },
  HIGH: { bg: 'bg-amber-500/15', border: 'border-amber-500/30', text: 'text-amber-400' },
  MEDIUM: { bg: 'bg-blue-500/15', border: 'border-blue-500/30', text: 'text-blue-400' },
  LOW: { bg: 'bg-emerald-500/15', border: 'border-emerald-500/30', text: 'text-emerald-400' },
};

const VICTIM_CRITICALITY: Record<string, string> = {
  'Finance Hub': 'CRITICAL',
  'Gov Portal': 'HIGH',
  'Data Center': 'CRITICAL',
  'CDN Edge': 'HIGH',
  'Cloud Region': 'MEDIUM',
};

function InfoRow({ label, value, color }: { label: string; value: string; color?: string }) {
  return (
    <div className="flex items-center justify-between py-1.5">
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

function BandwidthBar({ volume, maxVolume = 100000 }: { volume: number; maxVolume?: number }) {
  const pct = Math.min((volume / maxVolume) * 100, 100);
  const color = pct > 70 ? '#F87171' : pct > 40 ? '#FBBF24' : '#34D399';
  const label = pct > 70 ? 'Critical' : pct > 40 ? 'Elevated' : 'Normal';

  return (
    <div className="space-y-1.5">
      <div className="flex items-center justify-between">
        <span className="text-[10px] text-text-dim">Pipe Saturation</span>
        <span className="text-[10px] font-mono" style={{ color }}>{label}</span>
      </div>
      <div className="h-[6px] bg-white/5 rounded-full overflow-hidden">
        <div
          className="h-full rounded-full transition-[width] duration-700"
          style={{ width: `${pct}%`, backgroundColor: color }}
        />
      </div>
      <div className="text-right text-[10px] font-mono text-text-dim">{volume.toLocaleString()} rps · {pct.toFixed(0)}%</div>
    </div>
  );
}

export const TargetAnalysis = memo(function TargetAnalysis() {
  const selectedAttackId = useAttackStore((s) => s.selectedAttackId);
  const attacks = useAttackStore((s) => s.attacks);

  const attack = selectedAttackId ? attacks.find((a) => a.id === selectedAttackId) : null;

  const analysis = useMemo(() => {
    if (!attack) return null;

    // Derive port from protocol or metadata
    const protocolLower = (attack.protocol || '').toLowerCase();
    let port = 80;
    if (protocolLower === 'dns') port = 53;
    else if (protocolLower === 'https') port = 443;
    else if (protocolLower === 'tcp') port = 443;
    else if (protocolLower === 'udp') port = 53;

    const service = SERVICE_MAP[port] || { name: attack.protocol || 'Unknown', category: 'Unknown' };
    const victimName = attack.target?.city || 'Unknown';
    const criticality = VICTIM_CRITICALITY[victimName] || 'MEDIUM';
    const critStyle = CRITICALITY_STYLES[criticality] || CRITICALITY_STYLES.MEDIUM;

    return {
      port,
      serviceName: service.name,
      serviceCategory: service.category,
      victimName,
      country: attack.target.country,
      criticality,
      critStyle,
      volume: attack.volume,
      protocol: attack.protocol || '—',
      packetSize: attack.packetSize || 0,
    };
  }, [attack]);

  if (!attack || !analysis) {
    return (
      <div className="p-5">
        <div className="text-[11px] font-semibold text-text-dim uppercase tracking-wider mb-2">Target Analysis</div>
        <div className="text-[11px] text-text-dim/60">Select an attack to view impact</div>
      </div>
    );
  }

  return (
    <div className="p-5 border-b border-white/[0.06]">
      <div className="text-[11px] font-semibold text-text-dim uppercase tracking-wider mb-3">Target Analysis</div>

      {/* Target Identity + Criticality */}
      <div className="flex items-center justify-between mb-4">
        <div>
          <div className="text-[13px] font-semibold text-text-primary">{analysis.victimName}</div>
          <div className="text-[10px] text-text-dim">{analysis.country}</div>
        </div>
        <div className={`px-2.5 py-1 rounded-full border text-[10px] font-bold ${analysis.critStyle.bg} ${analysis.critStyle.border} ${analysis.critStyle.text}`}>
          {analysis.criticality}
        </div>
      </div>

      {/* Service Info */}
      <div className="space-y-0">
        <InfoRow label="Port" value={`Port ${analysis.port}`} color="#60A5FA" />
        <InfoRow label="Service" value={analysis.serviceName} />
        <InfoRow label="Category" value={analysis.serviceCategory} />
        <InfoRow label="Protocol" value={analysis.protocol} />
        <InfoRow label="Packet Size" value={analysis.packetSize > 0 ? `${analysis.packetSize} bytes` : '—'} />
      </div>

      {/* Bandwidth Impact */}
      <div className="mt-4">
        <BandwidthBar volume={analysis.volume} />
      </div>
    </div>
  );
});
