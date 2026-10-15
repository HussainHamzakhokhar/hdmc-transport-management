import { cn, tripStatusLabel, tripStatusColor, paymentStatusColor } from "@/lib/utils";
import type { TripStatus, PaymentStatus, ReachingStatus } from "@/types";

interface StatusBadgeProps {
  status: string;
  type?: "trip" | "payment" | "reaching";
}

export default function StatusBadge({ status, type = "trip" }: StatusBadgeProps) {
  let colorClass = "";
  let label = status;

  if (type === "trip") {
    colorClass = tripStatusColor(status as TripStatus);
    label = tripStatusLabel(status as TripStatus);
  } else if (type === "payment") {
    colorClass = paymentStatusColor(status as PaymentStatus);
  } else {
    const map: Record<string, string> = {
      PENDING: "bg-yellow-100 text-yellow-800",
      REACHED: "bg-blue-100 text-blue-700",
      VERIFIED: "bg-green-100 text-green-700",
      REJECTED: "bg-red-100 text-red-700",
    };
    colorClass = map[status] ?? "bg-gray-100 text-gray-700";
  }

  return (
    <span className={cn("inline-flex px-2.5 py-1 rounded-full text-xs font-semibold", colorClass)}>
      {label}
    </span>
  );
}
