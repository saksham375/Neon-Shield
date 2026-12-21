'use client';

import { memo, useState, useEffect } from 'react';
import { useAttackStore } from '@/store/useAttackStore';
import { Shield, ShieldOff, Filter, Download, Loader2, AlertCircle, History } from 'lucide-react';

export const MitigationControls = memo(function MitigationControls() {
  const selectedAttackId = useAttackStore((s) => s.selectedAttackId);
  const attacks = useAttackStore((s) => s.attacks);
  const squelchLowConfidence = useAttackStore((s) => s.squelchLowConfidence);
  const toggleSquelch = useAttackStore((s) => s.toggleSquelch);
  const addMitigationAction = useAttackStore((s) => s.addMitigationAction);
  const addIncident = useAttackStore((s) => s.addIncident);

  const [blacklisted, setBlacklisted] = useState(false);
  const [blacklistLoading, setBlacklistLoading] = useState(false);
  const [scrubbing, setScrubbing] = useState(false);
  const [scrubbingLoading, setScrubbingLoading] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [lastAction, setLastAction] = useState<string | null>(null);

  const attack = selectedAttackId ? attacks.find((a) => a.id === selectedAttackId) : null;

  useEffect(() => {
    setBlacklisted(false);
    setLastAction(null);
  }, [selectedAttackId]);

  const handleBlacklist = async () => {
    if (blacklisted || blacklistLoading || !attack) return;
    setBlacklistLoading(true);

    try {
      const ip = attack.source.ip || attack.source.ipHash;
      const res = await fetch(
        `/api/mitigate/block-ip?ip=${encodeURIComponent(ip || '')}&attack_id=${attack.id}&mock=true`,
        { method: 'POST' }
      );
      const data = await res.json();

      if (data.success) {
        setBlacklisted(true);
        setLastAction(data.action?.result?.message || `IP ${ip} blocked`);
        addMitigationAction(data.action);
      }
    } catch (err) {
      console.error('Block failed:', err);
      setLastAction('Block failed — check console');
    } finally {
      setBlacklistLoading(false);
    }
  };

  const handleCreateIncident = async () => {
    if (!attack) return;

    try {
      const title = `${attack.type.replace('_flood', '').toUpperCase()} Flood from ${attack.source.country}`;
      const res = await fetch(
        `/api/incidents?title=${encodeURIComponent(title)}&severity=HIGH&attack_id=${attack.id}`,
        { method: 'POST' }
      );
      const incident = await res.json();
      addIncident(incident);
      setLastAction(`Incident ${incident.id} created`);
    } catch (err) {
      console.error('Incident creation failed:', err);
    }
  };

  const handleScrub = () => {
    if (scrubbing || scrubbingLoading) return;
    setScrubbingLoading(true);
    setTimeout(() => {
      setScrubbing(true);
      setScrubbingLoading(false);
      setLastAction('Traffic routed to scrubbing center');
    }, 2000);
  };

  const handleExport = () => {
    setExporting(true);
    const data = attacks.map((a) => ({
      id: a.id,
      timestamp: a.timestamp,
      type: a.type,
      confidence: a.confidence,
      volume: a.volume,
      source_country: a.source.country,
      target_country: a.target.country,
      protocol: a.protocol,
    }));
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `neon-shield-export-${new Date().toISOString().slice(0, 19)}.json`;
    a.click();
    URL.revokeObjectURL(url);
    setTimeout(() => setExporting(false), 1000);
  };

  return (
    <div className="p-5 space-y-3">
      <div className="text-[11px] font-semibold text-text-dim uppercase tracking-wider mb-2">
        Mitigation Controls
      </div>

      {/* Blacklist Button */}
      {blacklistLoading ? (
        <div className="flex items-center gap-2 py-2 px-4 rounded-xl bg-white/5 border border-white/10">
          <Loader2 size={12} className="text-accent animate-spin" />
          <span className="text-[11px] font-mono text-accent">
            Null-routing {attack?.source.ipHash?.slice(0, 8)}...
          </span>
        </div>
      ) : blacklisted ? (
        <div className="flex items-center gap-2 py-2 px-4 rounded-xl bg-red-500/10 border border-red-500/20">
          <ShieldOff size={12} className="text-red-400" />
          <span className="text-[11px] font-mono text-red-400">IP Blacklisted</span>
        </div>
      ) : (
        <button
          onClick={handleBlacklist}
          disabled={!attack}
          className="w-full flex items-center gap-2 py-2 px-4 rounded-xl border border-white/10 text-text-dim hover:text-red-400 hover:border-red-500/30 hover:bg-red-500/5 transition-all disabled:opacity-30 disabled:cursor-not-allowed"
        >
          <Shield size={12} />
          <span className="text-[11px] font-semibold">Null-Route Attacker IP</span>
        </button>
      )}

      {/* Scrubbing Button */}
      {scrubbingLoading ? (
        <div className="flex items-center gap-2 py-2 px-4 rounded-xl bg-white/5 border border-white/10">
          <Loader2 size={12} className="text-amber-400 animate-spin" />
          <span className="text-[11px] font-mono text-amber-400">Routing to scrubbing center...</span>
        </div>
      ) : scrubbing ? (
        <div className="flex items-center gap-2 py-2 px-4 rounded-xl bg-emerald-500/10 border border-emerald-500/20">
          <Shield size={12} className="text-emerald-400" />
          <span className="text-[11px] font-mono text-emerald-400">Scrubbing Active</span>
        </div>
      ) : (
        <button
          onClick={handleScrub}
          className="w-full flex items-center gap-2 py-2 px-4 rounded-xl border border-white/10 text-text-dim hover:text-amber-400 hover:border-amber-500/30 hover:bg-amber-500/5 transition-all"
        >
          <Shield size={12} />
          <span className="text-[11px] font-semibold">Route to Scrubbing Center</span>
        </button>
      )}

      {/* Create Incident Button */}
      <button
        onClick={handleCreateIncident}
        disabled={!attack}
        className="w-full flex items-center gap-2 py-2 px-4 rounded-xl border border-white/10 text-text-dim hover:text-accent hover:border-accent/30 hover:bg-accent/5 transition-all disabled:opacity-30 disabled:cursor-not-allowed"
      >
        <AlertCircle size={12} />
        <span className="text-[11px] font-semibold">Create Incident</span>
      </button>

      {/* Squelch Toggle */}
      <button
        onClick={toggleSquelch}
        className={`w-full flex items-center gap-2 py-2 px-4 rounded-xl border transition-all ${
          squelchLowConfidence
            ? 'border-accent/30 bg-accent/5 text-accent'
            : 'border-white/10 text-text-dim hover:text-text-primary hover:border-white/20'
        }`}
      >
        <Filter size={12} />
        <span className="text-[11px] font-semibold">
          {squelchLowConfidence ? 'Squelch: ON' : 'Squelch: OFF'}
        </span>
        <span className="text-[9px] text-text-dim ml-auto">{'< 50%'}</span>
      </button>

      {/* Export */}
      <button
        onClick={handleExport}
        disabled={exporting}
        className="w-full flex items-center gap-2 py-2 px-4 rounded-xl border border-white/10 text-text-dim hover:text-text-primary hover:border-white/20 transition-all disabled:opacity-50"
      >
        {exporting ? <Loader2 size={12} className="animate-spin" /> : <Download size={12} />}
        <span className="text-[11px] font-semibold">Export Session Data</span>
      </button>

      {/* Last Action Feedback */}
      {lastAction && (
        <div className="mt-2 py-2 px-3 rounded-lg bg-accent/5 border border-accent/20">
          <div className="flex items-center gap-1.5">
            <History size={10} className="text-accent" />
            <span className="text-[10px] font-mono text-accent truncate">{lastAction}</span>
          </div>
        </div>
      )}
    </div>
  );
});
