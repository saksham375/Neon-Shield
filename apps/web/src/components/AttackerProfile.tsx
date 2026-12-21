'use client';

import { memo, useMemo } from 'react';
import { useAttackStore, Attack } from '@/store/useAttackStore';

const PERSONA_STYLES: Record<string, { bg: string; border: string; text: string; label: string }> = {
  'Data Center': { bg: 'bg-blue-500/15', border: 'border-blue-500/30', text: 'text-blue-400', label: 'Data Center' },
  'ISP': { bg: 'bg-purple-500/15', border: 'border-purple-500/30', text: 'text-purple-400', label: 'ISP' },
  'VPN': { bg: 'bg-amber-500/15', border: 'border-amber-500/30', text: 'text-amber-400', label: 'VPN / Proxy' },
  'Tor Exit Node': { bg: 'bg-red-500/15', border: 'border-red-500/30', text: 'text-red-400', label: 'Tor Exit Node' },
  'Residential': { bg: 'bg-emerald-500/15', border: 'border-emerald-500/30', text: 'text-emerald-400', label: 'Residential' },
};

function ReputationGauge({ score }: { score: number }) {
  const color = score > 70 ? '#F87171' : score > 40 ? '#FBBF24' : '#34D399';
  const label = score > 70 ? 'High Risk' : score > 40 ? 'Moderate' : 'Low Risk';
  const r = 32;
  const circ = 2 * Math.PI * r;
  const offset = circ * (1 - score / 100);

  return (
    <div className="flex flex-col items-center">
      <svg width="80" height="80" viewBox="0 0 80 80" style={{ filter: `drop-shadow(0 0 10px ${color}25)` }}>
        <circle cx="40" cy="40" r={r} fill="none" stroke="rgba(255,255,255,0.06)" strokeWidth="5" />
        <circle
          cx="40" cy="40" r={r}
          fill="none"
          stroke={color}
          strokeWidth="5"
          strokeLinecap="round"
          strokeDasharray={circ}
          strokeDashoffset={offset}
          transform="rotate(-90 40 40)"
          style={{ transition: 'stroke-dashoffset 0.8s ease, stroke 0.3s ease' }}
        />
        <text x="40" y="37" textAnchor="middle" fill={color} fontSize="16" fontFamily="JetBrains Mono" fontWeight="700">
          {score}
        </text>
        <text x="40" y="49" textAnchor="middle" fill="#64748B" fontSize="7" fontFamily="Inter">
          {label}
        </text>
      </svg>
    </div>
  );
}

function InfoRow({ label, value, color, mono = true }: { label: string; value: string; color?: string; mono?: boolean }) {
  return (
    <div className="flex items-center justify-between py-1.5">
      <span className="text-[11px] text-text-dim">{label}</span>
      <span
        className={`text-[11px] ${mono ? 'font-mono' : ''} text-text-primary text-right max-w-[180px] truncate`}
        style={color ? { color } : undefined}
      >
        {value}
      </span>
    </div>
  );
}

export const AttackerProfile = memo(function AttackerProfile() {
  const selectedAttackId = useAttackStore((s) => s.selectedAttackId);
  const attacks = useAttackStore((s) => s.attacks);

  const attack = selectedAttackId ? attacks.find((a) => a.id === selectedAttackId) : null;

  const meta = useMemo(() => {
    if (!attack) return null;
    return {
      asn: attack.metadata?.source_asn || attack.source.asn || '—',
      isp: attack.metadata?.source_isp || attack.source.isp || '—',
      abuseConfidence: attack.metadata?.abuse_confidence ?? 0,
      totalReports: attack.metadata?.total_reports ?? 0,
      isTor: attack.metadata?.is_tor ?? false,
      usageType: attack.metadata?.usage_type || 'Unknown',
      threatType: attack.metadata?.threat_type || 'unknown',
    };
  }, [attack]);

  if (!attack || !meta) {
    return (
      <div className="p-5">
        <div className="text-[11px] font-semibold text-text-dim uppercase tracking-wider mb-2">Attacker Profile</div>
        <div className="text-[11px] text-text-dim/60">Select an attack to view profile</div>
      </div>
    );
  }

  const personaStyle = PERSONA_STYLES[meta.usageType] || PERSONA_STYLES['Residential'];

  return (
    <div className="p-5 border-b border-white/[0.06]">
      <div className="text-[11px] font-semibold text-text-dim uppercase tracking-wider mb-3">Attacker Profile</div>

      {/* Reputation Gauge + Persona */}
      <div className="flex items-center gap-4 mb-4">
        <ReputationGauge score={meta.abuseConfidence} />
        <div className="flex-1 space-y-2">
          <div className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full border text-[10px] font-semibold ${personaStyle.bg} ${personaStyle.border} ${personaStyle.text}`}>
            {meta.isTor && <span className="w-1.5 h-1.5 rounded-full bg-red-400 animate-pulse" />}
            {personaStyle.label}
          </div>
          <div className="text-[10px] text-text-dim">
            {meta.threatType === 'botnet' ? 'Botnet Node' : 'Proxy / Relay'}
          </div>
        </div>
      </div>

      {/* ASN + Network Info */}
      <div className="space-y-0">
        <InfoRow label="ASN" value={meta.asn} color="#60A5FA" />
        <InfoRow label="ISP" value={meta.isp} />
        <InfoRow label="Reports" value={`${meta.totalReports} total`} color={meta.totalReports > 100 ? '#F87171' : meta.totalReports > 20 ? '#FBBF24' : '#34D399'} />
        <InfoRow label="Usage Type" value={meta.usageType} />
      </div>

      {/* Tor Warning */}
      {meta.isTor && (
        <div className="mt-3 px-3 py-2 rounded-lg bg-red-500/10 border border-red-500/20">
          <div className="text-[10px] font-semibold text-red-400 flex items-center gap-1.5">
            <span className="w-1.5 h-1.5 rounded-full bg-red-400 animate-pulse" />
            Tor Exit Node Detected
          </div>
          <div className="text-[9px] text-red-400/70 mt-0.5">
            Traffic routed through anonymous network — source may be obscured
          </div>
        </div>
      )}
    </div>
  );
});
