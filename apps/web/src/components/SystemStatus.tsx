'use client';

import { useState, useEffect, memo } from 'react';

interface SystemStatusProps {
  threatLevel: 'LOW' | 'MED' | 'HIGH';
  activeThreats?: number;
  countriesAffected?: number;
}

export const SystemStatus = memo(function SystemStatus({ threatLevel, activeThreats = 0, countriesAffected = 0 }: SystemStatusProps) {
  const [mounted, setMounted] = useState(false);
  const [time, setTime] = useState(new Date());
  const [uptime] = useState(() => Math.floor(Date.now() / 1000) - 142304);

  useEffect(() => {
    setMounted(true);
    const timer = setInterval(() => setTime(new Date()), 1000);
    return () => clearInterval(timer);
  }, []);

  const threatBarColor = {
    LOW: 'bg-safe',
    MED: 'bg-warning',
    HIGH: 'bg-critical',
  }[threatLevel];

  if (!mounted) {
    return (
      <header className="w-full z-50">
        <div className={`h-[2px] w-full ${threatBarColor}`} />
        <div className="h-8 glass-module rounded-none border-b border-white/[0.06]" />
      </header>
    );
  }

  const uptimeSeconds = Math.floor(time.getTime() / 1000) - uptime;
  const hours = Math.floor(uptimeSeconds / 3600);
  const minutes = Math.floor((uptimeSeconds % 3600) / 60);
  const seconds = uptimeSeconds % 60;
  const utcTime = time.toISOString().split('T')[1].split('.')[0];

  const threatTextColor = {
    LOW: 'text-safe',
    MED: 'text-warning',
    HIGH: 'text-critical',
  }[threatLevel];

  return (
    <header className="w-full z-50">
      <div className={`h-[2px] w-full ${threatBarColor}`} />
      <div className="h-8 flex items-center justify-between px-5 glass-module rounded-none border-b border-white/[0.06] font-sans text-[11px] text-text-dim">
        <div className="flex items-center gap-4">
          <div className="flex items-center gap-1.5">
            <span className="text-text-dim">UTC</span>
            <span className="text-text-primary font-mono">{utcTime}</span>
          </div>
          <div className="w-px h-3 bg-white/10" />
          <div className="flex items-center gap-1.5">
            <span className="text-text-dim">Uptime</span>
            <span className="text-text-primary font-mono">{hours}h {minutes}m</span>
          </div>
          <div className="w-px h-3 bg-white/10" />
          <div className="flex items-center gap-1.5">
            <span className="text-text-dim">Threats</span>
            <span className="text-accent font-mono font-semibold">{activeThreats}</span>
          </div>
          <div className="w-px h-3 bg-white/10" />
          <div className="flex items-center gap-1.5">
            <span className="text-text-dim">Regions</span>
            <span className="text-text-primary font-mono">{countriesAffected}</span>
          </div>
        </div>
        <div className="flex items-center gap-4">
          <div className="flex items-center gap-2">
            <div className="relative w-2 h-2">
              <div className="absolute inset-0 rounded-full bg-safe opacity-40" />
              <div className="absolute inset-0 rounded-full bg-safe" />
            </div>
            <span className="text-safe font-semibold tracking-tight">Live</span>
          </div>
          <div className="w-px h-3 bg-white/10" />
          <div className="flex items-center gap-1.5">
            <span className="text-text-dim">Threat</span>
            <span className={`font-semibold ${threatTextColor}`}>{threatLevel}</span>
          </div>
        </div>
      </div>
    </header>
  );
});
