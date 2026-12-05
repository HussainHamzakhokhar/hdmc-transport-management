"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  Truck, Building2, Users, FileText, TrendingUp, CheckCircle, Clock, AlertCircle,
  Banknote, Fuel, Package, Activity, Download, UserPlus, Megaphone, ClipboardList,
  Receipt, Gauge, Hourglass, ThumbsUp, ThumbsDown, Factory,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { toast } from "sonner";
import Header from "@/components/layout/Header";
import StatsCard, { type StatAccent } from "@/components/dashboard/StatsCard";
import RecentTrips from "@/components/dashboard/RecentTrips";
import Button from "@/components/ui/Button";
import { CrusherPlant, DumperTruck, Loader, RoadScene } from "@/components/brand/Illustrations";
import { dashboardApi } from "@/lib/api";
import { formatCurrency } from "@/lib/utils";
import type { DashboardData, DashboardStats, UserRole } from "@/types";
import { ROLE_LABELS } from "@/types";
import { useAuth } from "@/contexts/AuthContext";
import { useLiveRefresh } from "@/hooks/useLiveRefresh";

type Tile = {
  title: string;
  value: string | number;
  icon: LucideIcon;
  accent?: StatAccent;
  subtitle?: string;
  href?: string;
};

function TileGrid({ title, tiles, cols = "lg:grid-cols-4" }: { title?: string; tiles: Tile[]; cols?: string }) {
  return (
    <div>
      {title && (
        <h2 className="text-sm font-semibold text-gray-500 uppercase tracking-wider mb-3">{title}</h2>
      )}
      <div className={`grid grid-cols-1 sm:grid-cols-2 ${cols} gap-4`}>
        {tiles.map((t) => {
          const card = (
            <StatsCard title={t.title} value={t.value} icon={t.icon} accent={t.accent ?? "brand"} subtitle={t.subtitle} />
          );
          return t.href ? (
            <Link key={t.title} href={t.href} className="block hover:opacity-90 transition">
              {card}
            </Link>
          ) : (
            <div key={t.title}>{card}</div>
          );
        })}
      </div>
    </div>
  );
}

function CountGrid({ title, items }: { title: string; items: { label: string; value: number; icon: React.ElementType; href?: string }[] }) {
  return (
    <div>
      <h2 className="text-sm font-semibold text-gray-500 uppercase tracking-wider mb-3">{title}</h2>
      <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 xl:grid-cols-8 gap-4">
        {items.map(({ label, value, icon: Icon, href }) => {
          const body = (
            <div className="bg-white rounded-xl border border-gray-200 p-4 text-center h-full">
              <Icon className="w-5 h-5 text-gray-400 mx-auto mb-1" />
              <p className="text-xl font-bold text-gray-900">{value}</p>
              <p className="text-xs text-gray-400 mt-0.5">{label}</p>
            </div>
          );
          return href ? <Link key={label} href={href} className="hover:opacity-90">{body}</Link> : <div key={label}>{body}</div>;
        })}
      </div>
    </div>
  );
}

const money = (n: number) => formatCurrency(n ?? 0);

function tripTiles(s: DashboardStats): Tile[] {
  return [
    { title: "Today's Trips", value: s.trips_today, icon: Truck, accent: "blue", href: "/trips" },
    { title: "Active Trips", value: s.active_trips, subtitle: "Assigned → Reached", icon: Activity, accent: "cyan", href: "/trips" },
    { title: "Payment Pending", value: s.payment_pending_trips, icon: Clock, accent: "amber" },
    { title: "Completed", value: s.completed_trips, subtitle: "All time", icon: CheckCircle, accent: "emerald" },
  ];
}

function moneyTiles(s: DashboardStats): Tile[] {
  return [
    { title: "Total Fare", value: money(s.total_gross_fare), icon: TrendingUp, accent: "brand" },
    { title: "Commission", value: money(s.total_commission), icon: Building2, accent: "purple" },
    { title: "Fuel Deductions", value: money(s.total_fuel), icon: Fuel, accent: "orange" },
    { title: "Royalty", value: money(s.total_royalty), icon: Banknote, accent: "yellow" },
    { title: "Net Dumper Payment", value: money(s.total_net_payments), icon: CheckCircle, accent: "green" },
  ];
}

function AdminDashboard({ s }: { s: DashboardStats }) {
  return (
    <>
      <TileGrid
        title="Needs your attention"
        cols="lg:grid-cols-3 xl:grid-cols-6"
        tiles={[
          { title: "Access Requests", value: s.pending_access_requests, icon: UserPlus, accent: "purple", href: "/access-requests" },
          { title: "New Contracts", value: s.new_contracts, icon: ClipboardList, accent: "blue", href: "/contracts?status=SUBMITTED" },
          { title: "Pending Reviews", value: s.pending_contract_reviews, icon: Hourglass, accent: "amber", href: "/contracts" },
          { title: "Active Offers", value: s.active_offers, icon: Megaphone, accent: "cyan", href: "/offers" },
          { title: "Accepted — Confirm", value: s.accepted_offers, subtitle: "Awaiting your allocation", icon: ThumbsUp, accent: "emerald", href: "/offers" },
          { title: "Unfilled Dumpers", value: s.unfilled_dumpers, icon: Truck, accent: "orange", href: "/offers" },
        ]}
      />
      <TileGrid title="Trips" tiles={tripTiles(s)} />
      <TileGrid title="Financial summary — all trips" cols="md:grid-cols-3 lg:grid-cols-5" tiles={moneyTiles(s)} />
      <TileGrid
        title="Bills & pay orders"
        tiles={[
          { title: "Outstanding to Pay", value: money(s.pending_payments_amount), icon: Receipt, accent: "amber", href: "/bills?status=UNPAID" },
          { title: "Paid", value: money(s.paid_amount), icon: CheckCircle, accent: "emerald", href: "/bills?status=PAID" },
          { title: "Due from Contractors", value: money(s.receivable_outstanding), icon: Banknote, accent: "blue", href: "/bills?bill_type=CONTRACTOR" },
          { title: "Unpaid Bills", value: s.unpaid_bills, icon: AlertCircle, accent: "orange", href: "/bills?status=UNPAID" },
        ]}
      />
      <TileGrid
        title="Fuel & material"
        tiles={[
          { title: "Fuel Transactions", value: s.fuel_transactions, icon: Fuel, accent: "orange", href: "/fuel-station" },
          { title: "Fuel Litres", value: Number(s.fuel_liters ?? 0).toLocaleString("en-PK"), icon: Gauge, accent: "cyan" },
          { title: "Fuel Amount", value: money(s.fuel_amount), icon: Fuel, accent: "purple" },
          { title: "Material Cost", value: money(s.material_amount), subtitle: `${s.material_loadings} loading(s)`, icon: Factory, accent: "brand", href: "/loadings" },
        ]}
      />
      <CountGrid
        title="Platform"
        items={[
          { label: "Contractors", value: s.total_contractors, icon: Building2, href: "/contractors" },
          { label: "Addas", value: s.total_addas, icon: Package, href: "/addas" },
          { label: "Dumper Owners", value: s.total_dumper_owners, icon: Users, href: "/dumper-owners" },
          { label: "Dumpers", value: s.total_dumpers, icon: Truck, href: "/dumpers" },
          { label: "Drivers", value: s.total_drivers, icon: Users, href: "/drivers" },
          { label: "Material Providers", value: s.total_material_providers, icon: Factory, href: "/materials" },
          { label: "Fuel Providers", value: s.total_fuel_providers, icon: Fuel, href: "/fuel-stations" },
          { label: "Contracts", value: s.total_contracts, icon: FileText, href: "/contracts" },
        ]}
      />
    </>
  );
}

function TransporterDashboard({ s, role }: { s: DashboardStats; role: UserRole }) {
  return (
    <>
      <CountGrid
        title={role === "ADDA_MANAGER" ? "Adda fleet" : "My fleet"}
        items={[
          { label: "Dumpers", value: s.total_dumpers, icon: Truck, href: "/dumpers" },
          { label: "Drivers", value: s.total_drivers, icon: Users, href: "/drivers" },
          { label: "Available", value: s.available_dumpers, icon: CheckCircle, href: "/dumpers" },
          { label: "On Trips", value: s.busy_dumpers, icon: Activity, href: "/trips" },
          { label: "Contracts Taken", value: s.total_contracts, icon: FileText, href: "/offers" },
          ...(role === "ADDA_MANAGER" ? [{ label: "Dumper Owners", value: s.total_dumper_owners, icon: Users, href: "/dumper-owners" }] : []),
        ]}
      />
      <TileGrid
        title="Offers"
        tiles={[
          { title: "Offers Received", value: s.offers_received, icon: Megaphone, accent: "blue", href: "/offers" },
          { title: "Awaiting Your Reply", value: s.offers_pending_response, icon: Hourglass, accent: "amber", href: "/offers" },
          { title: "Accepted", value: s.offers_accepted, subtitle: `${s.offers_confirmed} confirmed by Jeevay Rana Brothers`, icon: ThumbsUp, accent: "emerald", href: "/offers" },
          { title: "Declined", value: s.offers_declined, icon: ThumbsDown, accent: "purple", href: "/offers" },
        ]}
      />
      <TileGrid title="Trips" tiles={tripTiles(s)} />
      <TileGrid title="Earnings & costs" cols="md:grid-cols-3 lg:grid-cols-5" tiles={moneyTiles(s)} />
      <TileGrid
        title="Settlement"
        cols="lg:grid-cols-2"
        tiles={[
          { title: "Outstanding (to be paid to you)", value: money(s.pending_payments_amount), icon: Receipt, accent: "amber", href: "/bills" },
          { title: "Paid", value: money(s.paid_amount), icon: CheckCircle, accent: "emerald", href: "/bills" },
        ]}
      />
    </>
  );
}

function ContractorDashboard({ s }: { s: DashboardStats }) {
  return (
    <>
      <TileGrid
        title="My contracts"
        tiles={[
          { title: "Contracts", value: s.total_contracts, icon: ClipboardList, accent: "blue", href: "/contracts" },
          { title: "Open", value: s.open_contracts, subtitle: "Submitted → in progress", icon: Hourglass, accent: "amber", href: "/contracts" },
          { title: "Active Trips", value: s.active_trips, icon: Activity, accent: "cyan", href: "/trips" },
          { title: "Delivered Trips", value: s.completed_trips, icon: CheckCircle, accent: "emerald", href: "/trips" },
        ]}
      />
      <TileGrid
        title="Payments"
        cols="lg:grid-cols-3"
        tiles={[
          { title: "Amount Due to Jeevay Rana Brothers", value: money(s.pending_payments_amount), icon: Receipt, accent: "amber", href: "/bills" },
          { title: "Paid to Jeevay Rana Brothers", value: money(s.paid_amount), icon: CheckCircle, accent: "emerald", href: "/bills" },
          { title: "Royalty on My Trips", value: money(s.total_royalty), icon: Banknote, accent: "yellow" },
        ]}
      />
    </>
  );
}

function ProviderDashboard({ s, role }: { s: DashboardStats; role: UserRole }) {
  const fuel = role === "FUEL_PROVIDER";
  return (
    <>
      <TileGrid
        title={fuel ? "Fuel supplied" : "Material loaded"}
        tiles={
          fuel
            ? [
                { title: "Fuel Transactions", value: s.fuel_transactions, icon: Fuel, accent: "orange", href: "/fuel-station" },
                { title: "Litres Supplied", value: Number(s.fuel_liters ?? 0).toLocaleString("en-PK"), icon: Gauge, accent: "cyan" },
                { title: "Fuel Amount", value: money(s.fuel_amount), icon: Banknote, accent: "brand" },
                { title: "Unpaid Bills", value: s.unpaid_bills, icon: AlertCircle, accent: "amber", href: "/bills" },
              ]
            : [
                { title: "Loadings", value: s.material_loadings, icon: Factory, accent: "orange", href: "/loadings" },
                { title: "Material Amount", value: money(s.material_amount), icon: Banknote, accent: "brand" },
                { title: "Trips at My Source", value: s.total_trips, icon: Truck, accent: "cyan", href: "/trips" },
                { title: "Unpaid Bills", value: s.unpaid_bills, icon: AlertCircle, accent: "amber", href: "/bills" },
              ]
        }
      />
      <TileGrid
        title="Payments from Jeevay Rana Brothers"
        cols="lg:grid-cols-2"
        tiles={[
          { title: "Outstanding", value: money(s.pending_payments_amount), icon: Receipt, accent: "amber", href: "/bills" },
          { title: "Paid", value: money(s.paid_amount), icon: CheckCircle, accent: "emerald", href: "/bills" },
        ]}
      />
    </>
  );
}

export default function DashboardPage() {
  const { user } = useAuth();
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [exporting, setExporting] = useState(false);

  useEffect(() => {
    if (!user?.role) return;
    dashboardApi.getForRole(user.role)
      .then(setData)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [user?.role]);

  // New trips / payments elsewhere → update the numbers quietly.
  useLiveRefresh(() => {
    if (user?.role) dashboardApi.getForRole(user.role).then(setData).catch(() => {});
  });

  async function exportExcel() {
    setExporting(true);
    try {
      await dashboardApi.exportExcel();
      toast.success("Excel report downloaded");
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Export failed");
    } finally {
      setExporting(false);
    }
  }

  if (loading) {
    return (
      <div className="flex-1 flex items-center justify-center">
        <div className="text-center">
          <div className="inline-block w-8 h-8 border-4 border-brand-600 border-t-transparent rounded-full animate-spin mb-3" />
          <p className="text-gray-500 text-sm">Loading dashboard…</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex-1 flex items-center justify-center">
        <div className="bg-red-50 border border-red-200 rounded-xl p-6 text-center max-w-sm">
          <AlertCircle className="w-8 h-8 text-red-500 mx-auto mb-2" />
          <p className="text-red-700 font-semibold">Unable to load dashboard</p>
          <p className="text-red-500 text-sm mt-1">{error}</p>
          <p className="text-gray-500 text-xs mt-2">Is the backend running? Check API connection.</p>
        </div>
      </div>
    );
  }

  const stats = data?.stats;
  if (!stats || !user) return null;
  const role = user.role;

  const today = new Date().toLocaleDateString("en-PK", {
    weekday: "long", day: "numeric", month: "long", year: "numeric",
  });
  const showMoneyTrips = role === "SUPER_ADMIN" || role === "ADDA_MANAGER" || role === "DUMPER_OWNER";

  return (
    <div className="flex-1">
      <Header
        title={`${ROLE_LABELS[role]} Dashboard`}
        subtitle={user.profile ? `${user.profile.name} · ${today}` : today}
        actions={
          <Button size="sm" variant="outline" icon={<Download className="w-4 h-4" />} loading={exporting} onClick={exportExcel}>
            Excel Report
          </Button>
        }
      />

      <div className="p-4 sm:p-6 space-y-6">
        <div className="no-print relative overflow-hidden rounded-xl bg-gradient-to-br from-[#0B2545] via-[#13395E] to-[#1a5288] text-white shadow-card">
          <RoadScene className="absolute inset-x-0 bottom-0 w-full h-24 opacity-40" />
          <div className="relative flex flex-col sm:flex-row sm:items-center justify-between gap-4 p-5 sm:p-7">
            <div className="max-w-xl">
              <p className="text-amber-300 text-sm font-semibold">Assalam o Alaikum,</p>
              <h2 className="text-2xl sm:text-3xl font-bold leading-tight">{user.full_name}</h2>
              <p className="text-blue-100 text-sm mt-2">
                Jeevay Rana Brothers Stone Suppliers — crush, sand, bricks and soil moved from the source to your site,
                with every trip, fuel slip and payment on record.
              </p>
              <div className="flex flex-wrap gap-2 mt-4 text-xs">
                <span className="bg-white/10 rounded-full px-3 py-1">{stats.total_trips} trips</span>
                <span className="bg-white/10 rounded-full px-3 py-1">{stats.active_trips} on the road</span>
                <span className="bg-amber-400/90 text-[#0B2545] font-semibold rounded-full px-3 py-1">{ROLE_LABELS[role]}</span>
              </div>
            </div>
            <div className="hidden sm:flex items-end gap-1 shrink-0">
              <CrusherPlant className="h-24 w-auto" />
              <Loader className="h-20 w-auto" />
              <DumperTruck className="h-24 w-auto" />
            </div>
          </div>
        </div>

        {!user.profile && role !== "SUPER_ADMIN" && (
          <div className="bg-amber-50 border border-amber-200 rounded-xl p-4 text-sm text-amber-800">
            Your login isn&apos;t linked to a Jeevay Rana Brothers record yet, so there is nothing to show. Ask the Jeevay Rana Brothers administrator to
            link your account (Access Requests → Assign role).
          </div>
        )}

        {role === "SUPER_ADMIN" && <AdminDashboard s={stats} />}
        {(role === "ADDA_MANAGER" || role === "DUMPER_OWNER") && <TransporterDashboard s={stats} role={role} />}
        {role === "CONTRACTOR" && <ContractorDashboard s={stats} />}
        {(role === "FUEL_PROVIDER" || role === "MATERIAL_PROVIDER") && <ProviderDashboard s={stats} role={role} />}
        {role === "DRIVER" && <TileGrid title="My trips" tiles={tripTiles(stats)} />}

        {showMoneyTrips && (
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
            <div className="bg-white rounded-xl border border-gray-200 p-4">
              <h3 className="text-sm font-semibold text-gray-900 mb-4">Trip Status Breakdown</h3>
              <div className="space-y-3">
                {[
                  { label: "Draft / Pending", value: stats.pending_trips, color: "bg-gray-400" },
                  { label: "Active", value: stats.active_trips, color: "bg-blue-500" },
                  { label: "Payment Pending", value: stats.payment_pending_trips, color: "bg-amber-500" },
                  { label: "Completed / Paid", value: stats.completed_trips, color: "bg-emerald-500" },
                  { label: "Cancelled", value: stats.cancelled_trips, color: "bg-red-400" },
                ].map(({ label, value, color }) => {
                  const pct = stats.total_trips > 0 ? (value / stats.total_trips) * 100 : 0;
                  return (
                    <div key={label}>
                      <div className="flex justify-between text-xs text-gray-600 mb-1">
                        <span>{label}</span>
                        <span className="font-semibold">{value}</span>
                      </div>
                      <div className="w-full bg-gray-100 rounded-full h-2">
                        <div className={`h-2 rounded-full ${color} transition-all`} style={{ width: `${pct}%` }} />
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            <div className="lg:col-span-2 bg-white rounded-xl border border-gray-200 p-4">
              <h3 className="text-sm font-semibold text-gray-900 mb-4">How the dumper settlement is calculated (average per trip)</h3>
              <div className="bg-gray-50 rounded-xl p-4 font-mono text-sm">
                <div className="flex justify-between py-1.5 border-b border-gray-200">
                  <span className="text-gray-600">Gross Fare</span>
                  <span className="font-semibold text-gray-800">
                    {formatCurrency(stats.total_trips ? stats.total_gross_fare / stats.total_trips : 0)}
                  </span>
                </div>
                <div className="flex justify-between py-1.5 border-b border-gray-200 text-red-600">
                  <span>– Commission</span>
                  <span>{formatCurrency(stats.total_trips ? stats.total_commission / stats.total_trips : 0)}</span>
                </div>
                <div className="flex justify-between py-1.5 border-b border-gray-200 text-red-600">
                  <span>– Fuel</span>
                  <span>{formatCurrency(stats.total_trips ? stats.total_fuel / stats.total_trips : 0)}</span>
                </div>
                <div className="flex justify-between py-1.5 border-b border-gray-200 text-red-600">
                  <span>– Royalty & material</span>
                  <span>{formatCurrency(stats.total_trips ? Math.max(stats.total_gross_fare - stats.total_commission - stats.total_fuel - stats.total_net_payments, 0) / stats.total_trips : 0)}</span>
                </div>
                <div className="flex justify-between py-2 text-emerald-700 font-bold text-base border-t-2 border-gray-300 mt-1">
                  <span>= Net Dumper Payment</span>
                  <span>{formatCurrency(stats.total_trips ? stats.total_net_payments / stats.total_trips : 0)}</span>
                </div>
              </div>
              <p className="text-xs text-gray-400 mt-3">
                Jeevay Rana Brothers pays the pump, the royalty and the material source, and recovers those amounts from the dumper&apos;s
                fare. A royalty the contractor pays directly is not deducted.
              </p>
            </div>
          </div>
        )}

        <RecentTrips trips={data?.recent_trips ?? []} />
      </div>
    </div>
  );
}
