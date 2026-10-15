import { cn, humanize, pillColor } from "@/lib/utils";

/** Small status badge for contract / offer / response / bill statuses. */
export default function Pill({ status, label, className }: { status: string; label?: string; className?: string }) {
  return (
    <span className={cn("inline-flex px-2 py-0.5 rounded-full text-xs font-medium whitespace-nowrap", pillColor(status), className)}>
      {label ?? humanize(status)}
    </span>
  );
}
