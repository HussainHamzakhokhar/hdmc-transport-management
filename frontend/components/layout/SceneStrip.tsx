"use client";

import { usePathname } from "next/navigation";
import { Art, RoadScene, type ArtName } from "@/components/brand/Illustrations";

/** Section picture + one-line motto for each area of the app. */
const SECTIONS: { prefix: string; art: ArtName; motto: string }[] = [
  { prefix: "/dashboard", art: "truck", motto: "Material moved safely, on time, every trip" },
  { prefix: "/access-requests", art: "worker", motto: "Everyone in the business, verified and approved" },
  { prefix: "/contracts", art: "contract", motto: "From the contractor's order to the last delivery" },
  { prefix: "/offers", art: "loader", motto: "Offers to addas and dumper owners — fair and quick" },
  { prefix: "/trips", art: "truck", motto: "Every dumper tracked from loading to site" },
  { prefix: "/fuel-station", art: "pump", motto: "Diesel given against the dispatch code and receipt" },
  { prefix: "/fuel-stations", art: "pump", motto: "Our partner pumps" },
  { prefix: "/fuel", art: "pump", motto: "Fuel recovered from the fare — counted once" },
  { prefix: "/loadings", art: "crusher", motto: "Crush, sand, bricks and soil — loaded as per receipt" },
  { prefix: "/bills", art: "receipt", motto: "Clear pay orders for every party" },
  { prefix: "/payments", art: "receipt", motto: "Every rupee recorded" },
  { prefix: "/receipts", art: "receipt", motto: "All receipts in one place" },
  { prefix: "/royalty", art: "receipt", motto: "Royalty paid and recovered correctly" },
  { prefix: "/measurements", art: "weighbridge", motto: "Weighed at the bridge, verified on site" },
  { prefix: "/contractors", art: "site", motto: "The builders we deliver for" },
  { prefix: "/addas", art: "loader", motto: "Our addas across the region" },
  { prefix: "/dumper-owners", art: "worker", motto: "The owners who keep the fleet moving" },
  { prefix: "/dumpers", art: "truck", motto: "The fleet" },
  { prefix: "/drivers", art: "worker", motto: "The drivers behind every delivery" },
  { prefix: "/materials", art: "crusher", motto: "Materials, rates and sources" },
  { prefix: "/marketplace", art: "loader", motto: "Buy and sell transport capacity" },
  { prefix: "/reports", art: "weighbridge", motto: "Numbers you can trust" },
  { prefix: "/audit-logs", art: "contract", motto: "Who changed what, and when" },
  { prefix: "/settings", art: "site", motto: "Company settings" },
];

export default function SceneStrip() {
  const path = usePathname() ?? "";
  if (/^\/trips\/[^/]+\/receipt/.test(path)) return null;
  const section = SECTIONS.filter((s) => path.startsWith(s.prefix)).sort((a, b) => b.prefix.length - a.prefix.length)[0]
    ?? SECTIONS[0];
  return (
    <div className="no-print relative h-20 sm:h-24 overflow-hidden border-b border-gray-200 bg-gradient-to-r from-brand-50 via-white to-amber-50">
      <RoadScene className="absolute inset-0 w-full h-full" />
      <div className="relative h-full flex items-center justify-between gap-3 px-4 sm:px-6">
        <p className="text-xs sm:text-sm font-semibold text-brand-900 bg-white/80 backdrop-blur-sm rounded-md px-2.5 py-1 shadow-sm max-w-[60%]">
          {section.motto}
        </p>
        <Art name={section.art} className="h-16 sm:h-20 w-auto drop-shadow-sm shrink-0" />
      </div>
    </div>
  );
}
