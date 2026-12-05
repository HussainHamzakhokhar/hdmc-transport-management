import Image from "next/image";
import { cn } from "@/lib/utils";

const HEIGHTS = {
  sm: 40,
  md: 48,
  lg: 56,
  xl: 160,
} as const;

export type BrandLogoSize = keyof typeof HEIGHTS;

export const COMPANY_NAME = "Jeevay Rana Brothers Stone Suppliers";

interface BrandLogoProps {
  size?: BrandLogoSize;
  className?: string;
  /** Navy plate — required on light surfaces so gold/dark artwork stays readable. */
  plated?: boolean;
  priority?: boolean;
}

/**
 * Jeevay Rana Brothers crest. The artwork is gold/dark and must sit on navy (#0B2545).
 */
export default function BrandLogo({
  size = "md",
  className,
  plated = true,
  priority = false,
}: BrandLogoProps) {
  const h = HEIGHTS[size];

  return (
    <div
      className={cn(
        "relative shrink-0 overflow-hidden",
        plated && "rounded-lg bg-primary p-1 border border-accent/40",
        className
      )}
      style={{ width: h, height: h }}
    >
      <Image
        src="/logo.png"
        alt="Jeevay Rana Brothers Stone Suppliers"
        fill
        className="object-contain"
        sizes={`${h}px`}
        priority={priority}
      />
    </div>
  );
}

export function AuthBrandHeader({
  subtitle,
  tagline,
}: {
  subtitle?: string;
  tagline?: string;
}) {
  return (
    <div className="bg-primary px-8 py-8 text-center border-b border-accent/30">
      <BrandLogo size="xl" className="mx-auto mb-3" plated={false} priority />
      <h1 className="text-2xl font-bold text-white tracking-wide">Jeevay Rana Brothers</h1>
      <p className="text-brand-200 text-sm mt-1 font-medium">Stone Suppliers</p>
      {subtitle && (
        <p className="text-white/80 text-sm mt-2">{subtitle}</p>
      )}
      {tagline && (
        <p className="text-accent text-xs mt-1.5 tracking-wide uppercase">{tagline}</p>
      )}
    </div>
  );
}

export function BrandLockup({ collapsed = false }: { collapsed?: boolean }) {
  return (
    <div className={cn("flex items-center gap-2.5", collapsed && "justify-center")}>
      <div className="flex flex-col items-center shrink-0">
        <BrandLogo size={collapsed ? "sm" : "sm"} plated={false} priority />
        {!collapsed && (
          <p className="text-white font-bold text-[11px] leading-none mt-1 tracking-wide">Jeevay Rana Brothers</p>
        )}
      </div>
      {!collapsed && (
        <p className="text-blue-200 text-[11px] leading-snug min-w-0 border-l border-white/10 pl-2.5">
          Stone Suppliers
        </p>
      )}
    </div>
  );
}
