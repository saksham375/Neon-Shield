'use client';

import { useState, useEffect, useCallback } from 'react';

const BOOT_LINES = [
  { text: '[OK] KERNEL LOADED...............', delay: 200 },
  { text: '[OK] INITIALIZING KAFKA PIPELINE', delay: 450 },
  { text: '[OK] LOADING XGBOOST CLASSIFIER', delay: 300 },
  { text: '[OK] CONNECTING GEOSPATIAL API', delay: 700 },
  { text: '[OK] MOUNTING THREAT INTEL FEEDS', delay: 500 },
  { text: '[READY] NEON-SHIELD v2.1 ONLINE', delay: 300 },
];

interface BootSequenceProps {
  onComplete: () => void;
}

export function BootSequence({ onComplete }: BootSequenceProps) {
  const [visibleLines, setVisibleLines] = useState(0);
  const [fading, setFading] = useState(false);

  const runSequence = useCallback(() => {
    let totalDelay = 0;
    BOOT_LINES.forEach((line, i) => {
      totalDelay += line.delay;
      setTimeout(() => setVisibleLines(i + 1), totalDelay);
    });
    setTimeout(() => setFading(true), totalDelay + 400);
    setTimeout(onComplete, totalDelay + 1000);
  }, [onComplete]);

  useEffect(() => {
    runSequence();
  }, [runSequence]);

  return (
    <div
      className="fixed inset-0 z-[9999] bg-void flex items-center justify-center transition-opacity duration-600"
      style={{ opacity: fading ? 0 : 1, pointerEvents: fading ? 'none' : 'auto' }}
    >
      <div className="w-[420px] font-mono text-[11px] leading-relaxed">
        {BOOT_LINES.slice(0, visibleLines).map((line, i) => (
          <div key={i} className="flex items-center gap-2">
            <span className={
              line.text.startsWith('[READY]')
                ? 'text-safe font-bold'
                : 'text-safe'
            }>
              {line.text}
            </span>
          </div>
        ))}
        {visibleLines < BOOT_LINES.length && (
          <span className="inline-block w-[7px] h-[13px] bg-safe boot-cursor" />
        )}
        {visibleLines >= BOOT_LINES.length && (
          <div className="mt-4 text-text-dim text-[9px] tracking-widest uppercase">
            System ready. Initializing HUD...
          </div>
        )}
      </div>
    </div>
  );
}
