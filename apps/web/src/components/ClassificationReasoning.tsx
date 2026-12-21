'use client';

import { memo } from 'react';
import { Attack, FeatureContribution } from '@/store/useAttackStore';

interface ClassificationReasoningProps {
  attack: Attack;
}

const IMPACT_COLORS: Record<string, string> = {
  HIGH: '#F87171',    // Red
  MEDIUM: '#FBBF24',  // Yellow
  LOW: '#34D399',     // Green
};

const IMPACT_BG: Record<string, string> = {
  HIGH: 'rgba(248, 113, 113, 0.15)',
  MEDIUM: 'rgba(251, 191, 36, 0.15)',
  LOW: 'rgba(52, 211, 153, 0.15)',
};

export const ClassificationReasoning = memo(function ClassificationReasoning({ 
  attack 
}: ClassificationReasoningProps) {
  const { probabilities, topFeatures, explanationText, type } = attack;
  
  if (!probabilities && !topFeatures && !explanationText) {
    return null;
  }
  
  return (
    <div className="space-y-4">
      {/* Section Header */}
      <div className="flex items-center gap-2">
        <div className="w-1.5 h-1.5 rounded-full bg-accent" />
        <span className="text-[11px] font-semibold text-text-dim uppercase tracking-wider">
          Classification Reasoning
        </span>
      </div>
      
      {/* Explanation Text */}
      {explanationText && (
        <div className="p-3 rounded-lg bg-accent/5 border border-accent/20">
          <p className="text-[11px] text-text-secondary leading-relaxed">
            {explanationText}
          </p>
        </div>
      )}
      
      {/* Top Features */}
      {topFeatures && topFeatures.length > 0 && (
        <div className="space-y-2">
          <span className="text-[10px] text-text-dim uppercase tracking-wider">
            Key Indicators
          </span>
          <div className="space-y-2">
            {topFeatures.map((feature, idx) => (
              <FeatureIndicator key={idx} feature={feature} />
            ))}
          </div>
        </div>
      )}
      
      {/* Probability Distribution */}
      {probabilities && (
        <div className="space-y-2">
          <span className="text-[10px] text-text-dim uppercase tracking-wider">
            Classification Confidence
          </span>
          <ProbabilityBar probabilities={probabilities} predictedType={type} />
        </div>
      )}
    </div>
  );
});


const FeatureIndicator = memo(function FeatureIndicator({ 
  feature 
}: { 
  feature: FeatureContribution;
}) {
  const impactColor = IMPACT_COLORS[feature.impact] || IMPACT_COLORS.LOW;
  const impactBg = IMPACT_BG[feature.impact] || IMPACT_BG.LOW;
  
  return (
    <div className="flex items-center gap-2 p-2 rounded-md" style={{ backgroundColor: impactBg }}>
      {/* Impact Badge */}
      <span 
        className="px-1.5 py-0.5 rounded text-[8px] font-bold"
        style={{ backgroundColor: impactColor, color: '#0a0a0f' }}
      >
        {feature.impact}
      </span>
      
      {/* Feature Info */}
      <div className="flex-1 min-w-0">
        <div className="text-[11px] text-text-primary font-medium truncate">
          {feature.display_name}
        </div>
        <div className="text-[9px] text-text-dim">
          {feature.value.toFixed(1)}{feature.unit} · {feature.direction}
        </div>
      </div>
      
      {/* Contribution Arrow */}
      <div className="text-[10px] font-mono" style={{ color: impactColor }}>
        {feature.contribution > 0 ? '▲' : '▼'} {Math.abs(feature.contribution).toFixed(2)}
      </div>
    </div>
  );
});


const ProbabilityBar = memo(function ProbabilityBar({ 
  probabilities, 
  predictedType 
}: { 
  probabilities: {
    udp_flood: number;
    syn_flood: number;
    http_flood: number;
    unknown: number;
  };
  predictedType: string;
}) {
  const types = ['udp_flood', 'syn_flood', 'http_flood', 'unknown'] as const;
  const colors: Record<string, string> = {
    udp_flood: '#FBBF24',
    syn_flood: '#FB923C',
    http_flood: '#F87171',
    unknown: '#60A5FA',
  };
  
  return (
    <div className="space-y-1.5">
      {types.map((type) => {
        const prob = probabilities[type] || 0;
        const isPredicted = type === predictedType;
        const color = colors[type];
        
        return (
          <div key={type} className="flex items-center gap-2">
            <span className={`text-[9px] font-mono w-12 ${isPredicted ? 'text-text-primary font-bold' : 'text-text-dim'}`}>
              {type.replace('_flood', '').replace('unknown', 'UNK').toUpperCase()}
            </span>
            <div className="flex-1 h-1.5 bg-white/5 rounded-full overflow-hidden">
              <div
                className="h-full rounded-full transition-[width] duration-500"
                style={{ width: `${prob * 100}%`, backgroundColor: color }}
              />
            </div>
            <span className={`text-[9px] font-mono w-10 text-right ${isPredicted ? 'text-text-primary font-bold' : 'text-text-dim'}`}>
              {(prob * 100).toFixed(0)}%
            </span>
          </div>
        );
      })}
    </div>
  );
});
