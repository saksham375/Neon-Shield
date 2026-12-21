'use client';
import React from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { ChevronDown } from 'lucide-react';

interface ExpandableModuleProps {
  id: string;
  title: string;
  summary?: React.ReactNode;
  children: React.ReactNode;
  isActive: boolean;
  onToggle: () => void;
  status?: 'critical' | 'warning' | 'safe';
}

const STATUS_LABELS: Record<string, string> = {
  critical: 'Critical',
  warning: 'Warning',
  safe: 'Stable',
};

const STATUS_CLASSES: Record<string, string> = {
  critical: 'pill-critical',
  warning: 'pill-warning',
  safe: 'pill-safe',
};

export function ExpandableModule({
  id,
  title,
  summary,
  children,
  isActive,
  onToggle,
  status,
}: ExpandableModuleProps) {
  return (
    <div className="mb-3 overflow-hidden glass-module hover-lift">
      {/* HEADER — The Clickable Trigger */}
      <div
        className="flex items-center justify-between px-4 py-3 cursor-pointer select-none group"
        onClick={onToggle}
      >
        <div className="flex items-center gap-3 min-w-0">
          <div className="glass-module-header truncate">{title}</div>
          {status && (
            <span className={`px-2 py-0.5 rounded-full text-[9px] font-semibold tracking-wide ${STATUS_CLASSES[status]}`}>
              {STATUS_LABELS[status]}
            </span>
          )}
        </div>
        <motion.div
          animate={{ rotate: isActive ? 180 : 0 }}
          transition={{ type: 'spring', stiffness: 300, damping: 30 }}
          className="shrink-0 ml-2"
        >
          <ChevronDown size={14} className="text-text-dim group-hover:text-accent transition-colors" />
        </motion.div>
      </div>

      {/* SUMMARY — Visible when collapsed */}
      <AnimatePresence initial={false}>
        {!isActive && summary && (
          <motion.div
            key={`summary-${id}`}
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.2 }}
            className="overflow-hidden"
          >
            <div className="px-4 pb-3">
              <div className="text-[11px] font-sans text-text-dim truncate">{summary}</div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* DETAIL — Visible when expanded */}
      <AnimatePresence initial={false}>
        {isActive && (
          <motion.div
            key={`detail-${id}`}
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{
              height: { type: 'spring', stiffness: 300, damping: 30 },
              opacity: { duration: 0.2 },
            }}
            className="overflow-hidden"
          >
            <div className="px-4 pb-4 pt-1 border-t border-white/[0.06]">
              {children}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
