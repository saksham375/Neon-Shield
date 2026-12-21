'use client';

import { memo, useMemo, useState, useEffect } from 'react';
import { useAttackStore } from '@/store/useAttackStore';

interface TelemetryData {
  kafkaLag: number;
  classificationLatency: number;
  packetDropRate: number;
  activeConnections: number;
  modelVersion: string;
  modelAccuracy: number;
}

function MetricBar({ label, value, max, unit, color }: { label: string; value: number; max: number; unit: string; color: string }) {
  const pct = Math.min((value / max) * 100, 100);
  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between">
        <span className="text-[10px] text-text-dim">{label}</span>
        <span className="text-[10px] font-mono text-text-primary">{value}{unit}</span>
      </div>
      <div className="h-[4px] bg-white/5 rounded-full overflow-hidden">
        <div
          className="h-full rounded-full transition-[width] duration-700"
          style={{ width: `${pct}%`, backgroundColor: color }}
        />
      </div>
    </div>
  );
}

function StatusDot({ color, pulse }: { color: string; pulse?: boolean }) {
  return (
    <span
      className={`inline-block w-1.5 h-1.5 rounded-full ${pulse ? 'animate-pulse' : ''}`}
      style={{ backgroundColor: color }}
    />
  );
}

export const PipelineHealth = memo(function PipelineHealth() {
  const attacks = useAttackStore((s) => s.attacks);
  const [telemetry, setTelemetry] = useState<TelemetryData>({
    kafkaLag: 142,
    classificationLatency: 12,
    packetDropRate: 0.3,
    activeConnections: 1,
    modelVersion: 'xgboost_v1',
    modelAccuracy: 0.94,
  });

  // Simulate telemetry fluctuations
  useEffect(() => {
    const interval = setInterval(() => {
      setTelemetry(prev => ({
        kafkaLag: Math.max(20, Math.min(800, prev.kafkaLag + (Math.random() - 0.5) * 30)),
        classificationLatency: Math.max(5, Math.min(50, prev.classificationLatency + (Math.random() - 0.5) * 4)),
        packetDropRate: Math.max(0, Math.min(5, prev.packetDropRate + (Math.random() - 0.5) * 0.3)),
        activeConnections: 1,
        modelVersion: prev.modelVersion,
        modelAccuracy: prev.modelAccuracy,
      }));
    }, 2000);
    return () => clearInterval(interval);
  }, []);

  const kafkaColor = telemetry.kafkaLag > 500 ? '#F87171' : telemetry.kafkaLag > 200 ? '#FBBF24' : '#34D399';
  const latencyColor = telemetry.classificationLatency > 30 ? '#F87171' : telemetry.classificationLatency > 15 ? '#FBBF24' : '#34D399';
  const dropColor = telemetry.packetDropRate > 2 ? '#F87171' : telemetry.packetDropRate > 0.5 ? '#FBBF24' : '#34D399';

  return (
    <div className="p-4 space-y-4">
      {/* Kafka Pipeline */}
      <div>
        <div className="flex items-center gap-2 mb-2">
          <StatusDot color={kafkaColor} pulse={telemetry.kafkaLag > 300} />
          <span className="text-[10px] font-semibold text-text-dim uppercase tracking-wider">Kafka Pipeline</span>
        </div>
        <MetricBar label="Consumer Lag" value={Math.round(telemetry.kafkaLag)} max={800} unit="ms" color={kafkaColor} />
      </div>

      {/* ML Classification */}
      <div>
        <div className="flex items-center gap-2 mb-2">
          <StatusDot color={latencyColor} />
          <span className="text-[10px] font-semibold text-text-dim uppercase tracking-wider">ML Classification</span>
        </div>
        <MetricBar label="Inference Latency" value={Math.round(telemetry.classificationLatency)} max={50} unit="ms" color={latencyColor} />
        <div className="flex items-center justify-between mt-1.5">
          <span className="text-[10px] text-text-dim">Model</span>
          <span className="text-[10px] font-mono text-accent">{telemetry.modelVersion}</span>
        </div>
        <div className="flex items-center justify-between">
          <span className="text-[10px] text-text-dim">Accuracy</span>
          <span className="text-[10px] font-mono text-safe">{(telemetry.modelAccuracy * 100).toFixed(1)}%</span>
        </div>
      </div>

      {/* System Metrics */}
      <div>
        <div className="flex items-center gap-2 mb-2">
          <StatusDot color={dropColor} pulse={telemetry.packetDropRate > 1} />
          <span className="text-[10px] font-semibold text-text-dim uppercase tracking-wider">System</span>
        </div>
        <MetricBar label="Packet Drop Rate" value={parseFloat(telemetry.packetDropRate.toFixed(2))} max={5} unit="%" color={dropColor} />
        <div className="flex items-center justify-between mt-1.5">
          <span className="text-[10px] text-text-dim">WS Clients</span>
          <span className="text-[10px] font-mono text-text-primary">{telemetry.activeConnections}</span>
        </div>
        <div className="flex items-center justify-between">
          <span className="text-[10px] text-text-dim">Events Processed</span>
          <span className="text-[10px] font-mono text-text-primary">{attacks.length}</span>
        </div>
      </div>
    </div>
  );
});
