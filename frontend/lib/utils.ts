import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";
import type { TripStatus, PaymentStatus, ReachingStatus, DumperStatus } from "@/types";

export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs));
}

/** Format a number as Pakistani Rupees */
export function formatCurrency(amount: number | null | undefined): string {
  if (amount === null || amount === undefined) return "—";
  return new Intl.NumberFormat("en-PK", {
    style: "currency",
    currency: "PKR",
    maximumFractionDigits: 0,
  }).format(amount);
}

/** Format weight in kg with commas */
export function formatWeight(kg: number | null | undefined): string {
  if (kg === null || kg === undefined) return "—";
  return `${kg.toLocaleString("en-PK")} kg`;
}

/** Format tons */
export function formatTons(tons: number | null | undefined): string {
  if (tons === null || tons === undefined) return "—";
  return `${tons.toFixed(3)} tons`;
}

/** Format a date string for display */
export function formatDate(dateStr: string | null | undefined): string {
  if (!dateStr) return "—";
  return new Date(dateStr).toLocaleDateString("en-PK", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}

/** Trip status → human-readable label */
export function tripStatusLabel(status: TripStatus): string {
  const map: Record<TripStatus, string> = {
    DRAFT: "Draft",
    ASSIGNED: "Assigned",
    BUILTY_ISSUED: "Builty Issued",
    LOADING: "Loading",
    LOADED: "Loaded",
    ON_ROUTE: "On Route",
    REACHED: "Reached",
    MEASUREMENT_VERIFIED: "Measurement Verified",
    PAYMENT_PENDING: "Payment Pending",
    PAID: "Paid",
    COMPLETED: "Completed",
    CANCELLED: "Cancelled",
  };
  return map[status] ?? status;
}

/** Trip status → Tailwind color classes */
export function tripStatusColor(status: TripStatus): string {
  const map: Record<TripStatus, string> = {
    DRAFT: "bg-gray-100 text-gray-700",
    ASSIGNED: "bg-blue-100 text-blue-700",
    BUILTY_ISSUED: "bg-indigo-100 text-indigo-700",
    LOADING: "bg-yellow-100 text-yellow-800",
    LOADED: "bg-orange-100 text-orange-700",
    ON_ROUTE: "bg-cyan-100 text-cyan-700",
    REACHED: "bg-purple-100 text-purple-700",
    MEASUREMENT_VERIFIED: "bg-teal-100 text-teal-700",
    PAYMENT_PENDING: "bg-amber-100 text-amber-800",
    PAID: "bg-green-100 text-green-700",
    COMPLETED: "bg-emerald-100 text-emerald-700",
    CANCELLED: "bg-red-100 text-red-700",
  };
  return map[status] ?? "bg-gray-100 text-gray-700";
}

export function paymentStatusColor(status: PaymentStatus): string {
  const map: Record<PaymentStatus, string> = {
    PENDING: "bg-yellow-100 text-yellow-800",
    PARTIAL: "bg-orange-100 text-orange-800",
    PAID: "bg-green-100 text-green-700",
  };
  return map[status] ?? "bg-gray-100 text-gray-700";
}

export function dumperStatusColor(status: DumperStatus): string {
  const map: Record<DumperStatus, string> = {
    AVAILABLE: "bg-green-100 text-green-700",
    ASSIGNED: "bg-blue-100 text-blue-700",
    LOADING: "bg-yellow-100 text-yellow-800",
    ON_ROUTE: "bg-cyan-100 text-cyan-700",
    DELIVERED: "bg-purple-100 text-purple-700",
    MAINTENANCE: "bg-orange-100 text-orange-700",
    INACTIVE: "bg-gray-100 text-gray-600",
  };
  return map[status] ?? "bg-gray-100 text-gray-700";
}

/** Truncate long strings */
export function truncate(str: string | null | undefined, len = 30): string {
  if (!str) return "—";
  return str.length > len ? str.slice(0, len) + "…" : str;
}

/** "UNDER_REVIEW" -> "Under Review" */
export function humanize(value: string | null | undefined): string {
  if (!value) return "—";
  return value
    .toLowerCase()
    .split("_")
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(" ");
}

const CONTRACT_STATUS_COLORS: Record<string, string> = {
  DRAFT: "bg-gray-100 text-gray-600",
  SUBMITTED: "bg-blue-100 text-blue-800",
  UNDER_REVIEW: "bg-indigo-100 text-indigo-800",
  CLARIFICATION_REQUESTED: "bg-orange-100 text-orange-800",
  APPROVED: "bg-teal-100 text-teal-800",
  REJECTED: "bg-red-100 text-red-800",
  PUBLISHED: "bg-cyan-100 text-cyan-800",
  ASSIGNED: "bg-purple-100 text-purple-800",
  IN_PROGRESS: "bg-amber-100 text-amber-800",
  ACTIVE: "bg-green-100 text-green-800",
  COMPLETED: "bg-emerald-100 text-emerald-800",
  SUSPENDED: "bg-yellow-100 text-yellow-800",
  CANCELLED: "bg-red-100 text-red-700",
};

export function contractStatusColor(status: string): string {
  return CONTRACT_STATUS_COLORS[status] ?? "bg-gray-100 text-gray-600";
}

/** Contract status as the Contractor sees it — "Published" etc. are HDMC-internal steps. */
export function contractStatusLabel(status: string, forContractor = false): string {
  if (status === "PUBLISHED" && forContractor) return "Arranging Dumpers";
  if (status === "ASSIGNED" && forContractor) return "Dumpers Allocated";
  if (status === "PUBLISHED") return "Published as Offer";
  return humanize(status);
}

const OFFER_STATUS_COLORS: Record<string, string> = {
  OPEN: "bg-blue-100 text-blue-800",
  PARTIALLY_ALLOCATED: "bg-amber-100 text-amber-800",
  FULLY_ALLOCATED: "bg-emerald-100 text-emerald-800",
  CLOSED: "bg-gray-100 text-gray-700",
  CANCELLED: "bg-red-100 text-red-700",
  PENDING: "bg-yellow-100 text-yellow-800",
  ACCEPTED: "bg-teal-100 text-teal-800",
  DECLINED: "bg-red-100 text-red-700",
  CONFIRMED: "bg-emerald-100 text-emerald-800",
  NOT_SELECTED: "bg-gray-100 text-gray-600",
  PARTIAL: "bg-orange-100 text-orange-800",
  PAID: "bg-green-100 text-green-700",
};

export function offerStatusColor(status: string): string {
  return OFFER_STATUS_COLORS[status] ?? "bg-gray-100 text-gray-600";
}

export function pillColor(status: string): string {
  return CONTRACT_STATUS_COLORS[status] ?? OFFER_STATUS_COLORS[status] ?? "bg-gray-100 text-gray-600";
}
