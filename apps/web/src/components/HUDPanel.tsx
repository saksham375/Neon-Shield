"use client";

import { motion, AnimatePresence } from "framer-motion";
import { ReactNode } from "react";

interface HUDPanelProps {
  children: ReactNode;
  title?: string;
  className?: string;
  position?: "top-left" | "top-right" | "bottom-left" | "bottom-right";
  animate?: boolean;
}

const positionStyles = {
  "top-left": "top-4 left-4",
  "top-right": "top-4 right-4",
  "bottom-left": "bottom-4 left-4",
  "bottom-right": "bottom-4 right-4",
};

export function HUDPanel({
  children,
  title,
  className = "",
  position,
  animate = true,
}: HUDPanelProps) {
  const Wrapper = animate ? motion.div : "div";
  const wrapperProps = animate
    ? {
        initial: { opacity: 0, scale: 0.95 },
        animate: { opacity: 1, scale: 1 },
        exit: { opacity: 0, scale: 0.95 },
        transition: { duration: 0.3, ease: "easeOut" },
      }
    : {};

  return (
    <Wrapper
      className={`glass-panel rounded-xl border border-cyan-500/20 overflow-hidden ${
        position ? `fixed ${positionStyles[position]} z-50` : ""
      } ${className}`}
      {...wrapperProps}
    >
      {title && (
        <div className="px-4 py-2 border-b border-cyan-500/20 bg-black/20">
          <h3 className="text-xs font-bold text-cyan-400 uppercase tracking-wider">
            {title}
          </h3>
        </div>
      )}
      <div className="p-4">{children}</div>
    </Wrapper>
  );
}

interface StatCardProps {
  label: string;
  value: string | number;
  icon?: ReactNode;
  trend?: "up" | "down" | "neutral";
  trendValue?: string;
  color?: "cyan" | "red" | "yellow" | "green" | "orange";
}

const colorStyles = {
  cyan: "text-cyan-400 border-cyan-500/30",
  red: "text-red-400 border-red-500/30",
  yellow: "text-yellow-400 border-yellow-500/30",
  green: "text-green-400 border-green-500/30",
  orange: "text-orange-400 border-orange-500/30",
};

const trendIcons = {
  up: "↑",
  down: "↓",
  neutral: "→",
};

export function StatCard({
  label,
  value,
  icon,
  trend,
  trendValue,
  color = "cyan",
}: StatCardProps) {
  return (
    <motion.div
      whileHover={{ scale: 1.02 }}
      className={`p-3 rounded-lg border bg-black/20 ${colorStyles[color]}`}
    >
      <div className="flex items-center justify-between">
        <span className="text-[10px] uppercase tracking-wider text-gray-500">
          {label}
        </span>
        {icon && <span className="text-lg">{icon}</span>}
      </div>
      <div className="mt-2 flex items-end gap-2">
        <span className={`text-2xl font-bold font-mono ${colorStyles[color].split(" ")[0]}`}>
          {typeof value === "number" ? value.toLocaleString() : value}
        </span>
        {trend && (
          <span
            className={`text-xs font-mono ${
              trend === "up" ? "text-red-400" : trend === "down" ? "text-green-400" : "text-gray-500"
            }`}
          >
            {trendIcons[trend]} {trendValue}
          </span>
        )}
      </div>
    </motion.div>
  );
}

interface GlowingOrbProps {
  color: "cyan" | "red" | "yellow" | "green" | "orange";
  size?: "sm" | "md" | "lg";
  pulse?: boolean;
}

const orbColors = {
  cyan: "bg-cyan-400",
  red: "bg-red-400",
  yellow: "bg-yellow-400",
  green: "bg-green-400",
  orange: "bg-orange-400",
};

const orbSizes = {
  sm: "w-2 h-2",
  md: "w-3 h-3",
  lg: "w-4 h-4",
};

export function GlowingOrb({ color, size = "md", pulse = true }: GlowingOrbProps) {
  return (
    <motion.div
      animate={
        pulse
          ? {
              scale: [1, 1.2, 1],
              opacity: [0.8, 1, 0.8],
            }
          : undefined
      }
      transition={
        pulse
          ? {
              duration: 2,
              repeat: Infinity,
              ease: "easeInOut",
            }
          : undefined
      }
      className={`rounded-full ${orbColors[color]} ${orbSizes[size]}`}
      style={{
        boxShadow: `0 0 20px ${color === "cyan" ? "#00ffff" : color === "red" ? "#ff0000" : color === "yellow" ? "#ffff00" : color === "green" ? "#00ff00" : "#ff8800"}`,
      }}
    />
  );
}

interface AnimatedCounterProps {
  value: number;
  duration?: number;
  decimals?: number;
  prefix?: string;
  suffix?: string;
}

export function AnimatedCounter({
  value,
  duration = 1,
  decimals = 0,
  prefix = "",
  suffix = "",
}: AnimatedCounterProps) {
  return (
    <motion.span
      key={value}
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3 }}
      className="font-mono"
    >
      {prefix}
      {typeof value === "number"
        ? value.toLocaleString(undefined, {
            minimumFractionDigits: decimals,
            maximumFractionDigits: decimals,
          })
        : value}
      {suffix}
    </motion.span>
  );
}
