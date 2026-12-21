"use client";

import { useState, useEffect, useRef, memo } from "react";
import { motion } from "framer-motion";
import { Attack } from "@/store/useAttackStore";

interface TimelineProps {
  attacks: Attack[];
  onTimeRangeSelect?: (start: number, end: number) => void;
}

export const AttackReplayTimeline = memo(function AttackReplayTimeline({ attacks, onTimeRangeSelect }: TimelineProps) {
  const [isPlaying, setIsPlaying] = useState(false);
  const [currentIndex, setCurrentIndex] = useState(0);
  const [playbackSpeed, setPlaybackSpeed] = useState(1);
  const [timeRange, setTimeRange] = useState({ start: 0, end: 0 });
  const timelineRef = useRef<HTMLDivElement>(null);

  const toNum = (t: string | number) => typeof t === 'number' ? t : new Date(t).getTime() / 1000;

  const sortedAttacks = [...attacks].sort((a, b) => toNum(a.timestamp) - toNum(b.timestamp));

  useEffect(() => {
    if (sortedAttacks.length > 0) {
      setTimeRange({
        start: toNum(sortedAttacks[0].timestamp),
        end: toNum(sortedAttacks[sortedAttacks.length - 1].timestamp),
      });
    }
  }, [attacks]);

  useEffect(() => {
    if (!isPlaying || sortedAttacks.length === 0) return;
    const interval = setInterval(() => {
      setCurrentIndex((prev) => {
        if (prev >= sortedAttacks.length - 1) {
          setIsPlaying(false);
          return prev;
        }
        return prev + 1;
      });
    }, 1000 / playbackSpeed);
    return () => clearInterval(interval);
  }, [isPlaying, playbackSpeed, sortedAttacks.length]);

  const formatTimestamp = (ts: string | number) => {
    const ms = typeof ts === 'number' ? (ts > 1e12 ? ts : ts * 1000) : new Date(ts).getTime();
    const date = new Date(ms);
    return date.toLocaleTimeString("en-US", { hour12: false, hour: "2-digit", minute: "2-digit", second: "2-digit" });
  };

  const getAttackColor = (type: string) => {
    const colors: Record<string, string> = {
      udp_flood: "#F4A261",
      syn_flood: "#E6864A",
      http_flood: "#E63946",
      unknown: "#4A9EFF",
    };
    return colors[type] || colors.unknown;
  };

  const handleTimelineClick = (e: React.MouseEvent<HTMLDivElement>) => {
    if (!timelineRef.current || sortedAttacks.length === 0) return;
    const rect = timelineRef.current.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const percentage = x / rect.width;
    const newIndex = Math.floor(percentage * sortedAttacks.length);
    setCurrentIndex(Math.max(0, Math.min(newIndex, sortedAttacks.length - 1)));
  };

  const handleSpeedChange = () => {
    setPlaybackSpeed((prev) => (prev >= 4 ? 0.5 : prev * 2));
  };

  const resetPlayback = () => {
    setIsPlaying(false);
    setCurrentIndex(0);
  };

  return (
    <div className="h-full flex flex-col">
      {/* Header */}
      <div className="flex items-center justify-between mb-2">
        <span className="system-id">REPLAY // TIMELINE</span>
        <div className="flex items-center gap-1">
          <button
            onClick={resetPlayback}
            className="p-1 rounded bg-panel-light hover:bg-border text-text-dim hover:text-text-primary transition-colors"
          >
            <svg className="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
            </svg>
          </button>
          <button
            onClick={handleSpeedChange}
            className="px-1.5 py-0.5 rounded bg-panel-light hover:bg-border text-[9px] font-mono text-accent hover:text-accent transition-colors"
          >
            {playbackSpeed}x
          </button>
          <button
            onClick={() => setIsPlaying(!isPlaying)}
            className="p-1 rounded bg-accent/20 hover:bg-accent/30 text-accent hover:text-accent transition-colors"
          >
            {isPlaying ? (
              <svg className="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10 9v6m4-6v6m7-3a9 9 0 11-18 0 9 9 0 0118 0z" />
              </svg>
            ) : (
              <svg className="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M14.752 11.168l-3.197-2.132A1 1 0 0010 9.87v4.263a1 1 0 001.555.832l3.197-2.132a1 1 0 000-1.664z" />
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
              </svg>
            )}
          </button>
        </div>
      </div>

      {/* Timeline Track */}
      <div
        ref={timelineRef}
        className="relative h-10 bg-panel rounded cursor-pointer mb-2 overflow-hidden border border-border/50"
        onClick={handleTimelineClick}
      >
        {sortedAttacks.map((attack, idx) => {
          const attackTime = toNum(attack.timestamp);
          const position = ((attackTime - timeRange.start) / (timeRange.end - timeRange.start || 1)) * 100;
          const isVisible = idx <= currentIndex;
          return (
            <motion.div
              key={attack.id}
              initial={{ scale: 0, opacity: 0 }}
              animate={{ scale: isVisible ? 1 : 0.5, opacity: isVisible ? 1 : 0.3 }}
              transition={{ duration: 0.2 }}
              className="absolute top-1/2 -translate-y-1/2 w-2 h-2 rounded-full animate-data-slam"
              style={{
                left: `${position}%`,
                backgroundColor: getAttackColor(attack.type),
                boxShadow: isVisible ? `0 0 8px ${getAttackColor(attack.type)}` : "none",
              }}
            />
          );
        })}
        <motion.div
          className="absolute top-0 bottom-0 w-0.5 bg-accent"
          animate={{ left: `${(currentIndex / (sortedAttacks.length - 1 || 1)) * 100}%` }}
          transition={{ duration: 0.1 }}
        />
      </div>

      {/* Controls */}
      <div className="flex items-center justify-between text-[9px] font-mono text-text-dim">
        <span>{formatTimestamp(timeRange.start)}</span>
        <span className="text-accent">
          {currentIndex + 1} / {sortedAttacks.length}
        </span>
        <span>{formatTimestamp(timeRange.end)}</span>
      </div>

      {/* Legend */}
      <div className="flex items-center gap-3 mt-2 pt-2 border-t border-border/30">
        {[
          { type: "udp_flood", label: "UDP" },
          { type: "syn_flood", label: "SYN" },
          { type: "http_flood", label: "HTTP" },
          { type: "unknown", label: "Unknown" },
        ].map(({ type, label }) => (
          <div key={type} className="flex items-center gap-1">
            <div
              className="w-1.5 h-1.5 rounded-full"
              style={{ backgroundColor: getAttackColor(type) }}
            />
            <span className="text-[8px] text-text-dim">{label}</span>
          </div>
        ))}
      </div>
    </div>
  );
});
