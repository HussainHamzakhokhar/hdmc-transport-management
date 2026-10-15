import { cn } from "@/lib/utils";
import type { LucideIcon } from "lucide-react";

export type StatAccent = "blue" | "cyan" | "amber" | "emerald" | "brand" | "purple" | "orange" | "yellow" | "green";

const ACCENT_BG: Record<StatAccent, string> = {
  blue: "bg-blue-600",
  cyan: "bg-cyan-600",
  amber: "bg-amber-600",
  emerald: "bg-emerald-600",
  brand: "bg-brand-800",
  purple: "bg-purple-600",
  orange: "bg-orange-600",
  yellow: "bg-yellow-600",
  green: "bg-green-600",
};

const ACCENT_TEXT_MUTED: Record<StatAccent, string> = {
  blue: "text-blue-100",
  cyan: "text-cyan-100",
  amber: "text-amber-100",
  emerald: "text-emerald-100",
  brand: "text-brand-200",
  purple: "text-purple-100",
  orange: "text-orange-100",
  yellow: "text-yellow-100",
  green: "text-green-100",
};

const ACCENT_ICON: Record<StatAccent, string> = {
  blue: "text-blue-200",
  cyan: "text-cyan-200",
  amber: "text-amber-200",
  emerald: "text-emerald-200",
  brand: "text-brand-300",
  purple: "text-purple-200",
  orange: "text-orange-200",
  yellow: "text-yellow-200",
  green: "text-green-200",
};

interface StatsCardProps {
  title: string;
  value: string | number;
  subtitle?: string;
  icon: LucideIcon;
  accent?: StatAccent;
  trend?: { value: string; positive: boolean };
}

export default function StatsCard({
  title, value, subtitle, icon: Icon, accent = "brand", trend,
}: StatsCardProps) {
  return (
    <div className={cn(
      "rounded-lg border border-black/10 shadow-card p-4",
      ACCENT_BG[accent]
    )}>
      <div className="flex items-start justify-between gap-3">
        <div className="flex-1 min-w-0">
          <p className={cn("text-xs font-medium truncate", ACCENT_TEXT_MUTED[accent])}>{title}</p>
          <p className="mt-1 text-lg font-bold text-white">{value}</p>
          {subtitle && <p className={cn("mt-0.5 text-[11px] truncate", ACCENT_TEXT_MUTED[accent])}>{subtitle}</p>}
          {trend && (
            <p className={cn("mt-1 text-[11px] font-medium", trend.positive ? "text-emerald-200" : "text-red-200")}>
              {trend.positive ? "↑" : "↓"} {trend.value}
            </p>
          )}
        </div>
        <Icon className={cn("w-4 h-4 flex-shrink-0 opacity-80", ACCENT_ICON[accent])} />
      </div>
    </div>
  );
}
