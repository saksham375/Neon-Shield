'use client';

import { memo, useMemo, useState, useEffect } from 'react';
import { useAttackStore } from '@/store/useAttackStore';

interface MetricState {
  kafkaLag: number[];
  inferenceLatency: number[];
  dropRate: number[];
  dlAnomalyScore: number[];
}

function SparklineMetric({
  label,
  data,
  unit,
  max,
  thresholds,
  current,
}: {
  label: string;
  data: number[];
  unit: string;
  max: number;
  thresholds: { warn: number; crit: number };
  current: number;
}) {
  const color = current > thresholds.crit ? '#EF4444' : current > thresholds.warn ? '#F59E0B' : '#34D399';
  const status = current > thresholds.crit ? 'crit' : current > thresholds.warn ? 'warn' : 'ok';
  const w = 120;
  const h = 24;

  // Build sparkline path
  const sparkPath = useMemo(() => {
    if (data.length < 2) return '';
    const maxVal = Math.max(...data, max * 0.1);
    const step = w / (data.length - 1);
    return data.map((v, i) => `${i * step},${h - (v / maxVal) * (h - 4) - 2}`).join(' ');
  }, [data, max]);

  // Build fill path
  const fillPath = useMemo(() => {
    if (data.length < 2) return '';
    const maxVal = Math.max(...data, max * 0.1);
    const step = w / (data.length - 1);
    const line = data.map((v, i) => `${i * step},${h - (v / maxVal) * (h - 4) - 2}`).join(' ');
    return `M 0,${h} L ${line} L ${w},${h} Z`;
  }, [data, max]);

  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-1.5">
          <span
            className={`inline-block w-1.5 h-1.5 rounded-full pipeline-${status}`}
            style={{ backgroundColor: color }}
          />
          <span className="text-[10px] text-text-dim">{label}</span>
        </div>
        <span className="text-[11px] font-mono font-bold" style={{ color }}>
          {typeof current === 'number' ? current.toFixed(1) : current}{unit}
        </span>
      </div>
      <svg width={w} height={h} className="w-full">
        <defs>
          <linearGradient id={`spark-fill-${label}`} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={color} stopOpacity="0.2" />
            <stop offset="100%" stopColor={color} stopOpacity="0" />
          </linearGradient>
        </defs>
        {fillPath && <path d={fillPath} fill={`url(#spark-fill-${label})`} />}
        {sparkPath && <polyline fill="none" stroke={color} strokeWidth="1.5" points={sparkPath} />}
        {/* Threshold line */}
        <line x1={0} y1={h - (thresholds.warn / max) * (h - 4) - 2} x2={w} y2={h - (thresholds.warn / max) * (h - 4) - 2} stroke="#F59E0B" strokeWidth="0.5" strokeDasharray="2,2" opacity={0.3} />
      </svg>
    </div>
  );
}

function ModelCard({ name, version, accuracy, latency, color }: {
  name: string;
  version: string;
  accuracy: number;
  latency: number;
  color: string;
}) {
  return (
    <div className="flex items-center gap-2 px-2 py-1.5 rounded-lg bg-white/[0.02] border border-white/[0.04]">
      <span className="w-1.5 h-1.5 rounded-full" style={{ backgroundColor: color }} />
      <div className="flex-1 min-w-0">
        <div className="text-[9px] font-semibold text-text-primary">{name}</div>
        <div className="text-[8px] text-text-dim font-mono">{version}</div>
      </div>
      <div className="text-right">
        <div className="text-[9px] font-mono font-bold" style={{ color }}>{(accuracy * 100).toFixed(1)}%</div>
        <div className="text-[8px] text-text-dim font-mono">{latency}ms</div>
      </div>
    </div>
  );
}

export const InfrastructureTelemetry = memo(function InfrastructureTelemetry() {
  const attacks = useAttackStore((s) => s.attacks);
  const [metrics, setMetrics] = useState<MetricState>({
    kafkaLag: [142],
    inferenceLatency: [12],
    dropRate: [0.3],
    dlAnomalyScore: [0.15],
  });

  // Simulate telemetry fluctuations
  useEffect(() => {
    const interval = setInterval(() => {
      setMetrics(prev => {
        const newLag = Math.max(20, Math.min(600, prev.kafkaLag[prev.kafkaLag.length - 1] + (Math.random() - 0.5) * 40));
        const newLatency = Math.max(3, Math.min(40, prev.inferenceLatency[prev.inferenceLatency.length - 1] + (Math.random() - 0.5) * 5));
        const newDrop = Math.max(0, Math.min(4, prev.dropRate[prev.dropRate.length - 1] + (Math.random() - 0.5) * 0.4));
        const newAnomaly = Math.max(0, Math.min(1, prev.dlAnomalyScore[prev.dlAnomalyScore.length - 1] + (Math.random() - 0.5) * 0.1));

        return {
          kafkaLag: [...prev.kafkaLag.slice(-29), newLag],
          inferenceLatency: [...prev.inferenceLatency.slice(-29), newLatency],
          dropRate: [...prev.dropRate.slice(-29), newDrop],
          dlAnomalyScore: [...prev.dlAnomalyScore.slice(-29), newAnomaly],
        };
      });
    }, 2000);
    return () => clearInterval(interval);
  }, []);

  const current = useMemo(() => ({
    kafkaLag: metrics.kafkaLag[metrics.kafkaLag.length - 1],
    inferenceLatency: metrics.inferenceLatency[metrics.inferenceLatency.length - 1],
    dropRate: metrics.dropRate[metrics.dropRate.length - 1],
    anomalyScore: metrics.dlAnomalyScore[metrics.dlAnomalyScore.length - 1],
  }), [metrics]);

  return (
    <div className="p-4 space-y-4">
      {/* Kafka Pipeline */}
      <div>
        <div className="text-[9px] font-semibold text-text-dim uppercase tracking-wider mb-2">Kafka Pipeline</div>
        <SparklineMetric
          label="Consumer Lag"
          data={metrics.kafkaLag}
          unit="ms"
          max={600}
          thresholds={{ warn: 200, crit: 400 }}
          current={current.kafkaLag}
        />
      </div>

      {/* XGBoost */}
      <div>
        <div className="text-[9px] font-semibold text-text-dim uppercase tracking-wider mb-2">XGBoost Classifier</div>
        <SparklineMetric
          label="Inference Latency"
          data={metrics.inferenceLatency}
          unit="ms"
          max={40}
          thresholds={{ warn: 15, crit: 30 }}
          current={current.inferenceLatency}
        />
        <div className="mt-1.5">
          <ModelCard name="Production" version="xgboost_v1" accuracy={0.94} latency={Math.round(current.inferenceLatency)} color="#34D399" />
        </div>
      </div>

      {/* Deep Learning */}
      <div>
        <div className="text-[9px] font-semibold text-text-dim uppercase tracking-wider mb-2">Deep Learning (TensorFlow)</div>
        <SparklineMetric
          label="Anomaly Score"
          data={metrics.dlAnomalyScore}
          unit=""
          max={1}
          thresholds={{ warn: 0.5, crit: 0.8 }}
          current={current.anomalyScore}
        />
        <div className="mt-1.5 space-y-1">
          <ModelCard name="LSTM Temporal" version="lstm_v1" accuracy={0.91} latency={8} color="#8B5CF6" />
          <ModelCard name="Autoencoder" version="ae_v1" accuracy={0.87} latency={5} color="#EC4899" />
        </div>
      </div>

      {/* System */}
      <div>
        <div className="text-[9px] font-semibold text-text-dim uppercase tracking-wider mb-2">System</div>
        <SparklineMetric
          label="Packet Drop Rate"
          data={metrics.dropRate}
          unit="%"
          max={4}
          thresholds={{ warn: 1, crit: 2.5 }}
          current={current.dropRate}
        />
        <div className="flex items-center justify-between mt-1.5 text-[9px]">
          <span className="text-text-dim">Events Processed</span>
          <span className="font-mono text-text-primary">{attacks.length}</span>
        </div>
        <div className="flex items-center justify-between text-[9px]">
          <span className="text-text-dim">WS Clients</span>
          <span className="font-mono text-text-primary">1</span>
        </div>
      </div>
    </div>
  );
});
