import Link from "next/link";
import type { RecentTripItem } from "@/types";
import { tripStatusLabel, tripStatusColor, formatCurrency, formatDate } from "@/lib/utils";
import { cn } from "@/lib/utils";

interface RecentTripsProps {
  trips: RecentTripItem[];
}

export default function RecentTrips({ trips }: RecentTripsProps) {
  if (!trips.length) {
    return (
      <div className="bg-white rounded-xl border border-gray-200 p-4">
        <h2 className="text-base font-semibold text-gray-900 mb-4">Recent Trips</h2>
        <p className="text-sm text-gray-400 text-center py-8">No trips recorded yet.</p>
      </div>
    );
  }

  return (
    <div className="bg-white rounded-xl border border-gray-200 overflow-hidden">
      <div className="px-6 py-4 border-b border-gray-100 flex items-center justify-between">
        <h2 className="text-base font-semibold text-gray-900">Recent Trips</h2>
        <Link href="/trips" className="text-sm text-brand-600 hover:text-brand-700 font-medium">
          View all →
        </Link>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="bg-gray-50 border-b border-gray-100">
              <th className="text-left px-4 py-3 font-medium text-gray-500 text-xs uppercase tracking-wide">Trip #</th>
              <th className="text-left px-4 py-3 font-medium text-gray-500 text-xs uppercase tracking-wide">Date</th>
              <th className="text-left px-4 py-3 font-medium text-gray-500 text-xs uppercase tracking-wide">Vehicle</th>
              <th className="text-left px-4 py-3 font-medium text-gray-500 text-xs uppercase tracking-wide">Material</th>
              <th className="text-left px-4 py-3 font-medium text-gray-500 text-xs uppercase tracking-wide">Route</th>
              <th className="text-right px-4 py-3 font-medium text-gray-500 text-xs uppercase tracking-wide">Fare</th>
              <th className="text-left px-4 py-3 font-medium text-gray-500 text-xs uppercase tracking-wide">Status</th>
            </tr>
          </thead>
          <tbody>
            {trips.map((trip) => (
              <tr key={trip.id} className="border-b border-gray-50 hover:bg-gray-50 transition-colors">
                <td className="px-4 py-3">
                  <Link href={`/trips/${trip.id}`} className="font-semibold text-brand-700 hover:underline">
                    {trip.trip_number}
                  </Link>
                  {trip.builty_number && (
                    <span className="text-xs text-gray-400 block">Builty: {trip.builty_number}</span>
                  )}
                </td>
                <td className="px-4 py-3 text-gray-600">{formatDate(trip.trip_date)}</td>
                <td className="px-4 py-3 font-mono text-xs text-gray-700">{trip.vehicle_number ?? "—"}</td>
                <td className="px-4 py-3 text-gray-600">{trip.material_name ?? "—"}</td>
                <td className="px-4 py-3 text-xs text-gray-500">
                  {trip.loading_point && trip.destination
                    ? `${trip.loading_point} → ${trip.destination}`
                    : trip.destination ?? "—"}
                </td>
                <td className="px-4 py-3 text-right font-medium text-gray-800">
                  {trip.gross_fare ? formatCurrency(trip.gross_fare) : "—"}
                </td>
                <td className="px-4 py-3">
                  <span className={cn(
                    "inline-flex px-2 py-0.5 rounded-full text-xs font-medium",
                    tripStatusColor(trip.trip_status as import("@/types").TripStatus)
                  )}>
                    {tripStatusLabel(trip.trip_status as import("@/types").TripStatus)}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
