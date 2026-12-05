"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useAuth } from "@/contexts/AuthContext";
import { cn } from "@/lib/utils";
import {
  LayoutDashboard, Users, Building2, Truck, UserCheck,
  ClipboardList, FileText, BarChart3, Settings,
  Package, MapPin, CreditCard, Fuel, Banknote, Scale, ShoppingCart,
  ChevronRight, ChevronsLeft, ChevronsRight, Menu, X, History,
  UserPlus, Megaphone, Receipt, FolderOpen,
} from "lucide-react";
import { useState } from "react";
import type { UserRole } from "@/types";
import { useSidebar } from "@/contexts/SidebarContext";
import { RoadScene } from "@/components/brand/Illustrations";
import OwnerFace from "@/components/brand/OwnerFace";
interface NavItem {
  label: string;
  href: string;
  icon: React.ElementType;
  roles?: UserRole[];
  built?: boolean;
}

/** Only routes with implemented pages, filtered by the signed-in role.
 * The backend enforces the same rules — hiding a link is only convenience. */
const ADMIN: UserRole[] = ["SUPER_ADMIN"];
const TRANSPORT: UserRole[] = ["SUPER_ADMIN", "ADDA_MANAGER", "DUMPER_OWNER"];
const NAV_ITEMS: NavItem[] = [
  { label: "Dashboard", href: "/dashboard", icon: LayoutDashboard, built: true },
  { label: "Access Requests", href: "/access-requests", icon: UserPlus, roles: ADMIN, built: true },
  { label: "Contracts", href: "/contracts", icon: ClipboardList, roles: ["SUPER_ADMIN", "CONTRACTOR"], built: true },
  { label: "Offers", href: "/offers", icon: Megaphone, roles: TRANSPORT, built: true },
  { label: "Trips / Builty", href: "/trips", icon: FileText, built: true },
  { label: "Fuel Entries", href: "/fuel-station", icon: Fuel, roles: ["FUEL_PROVIDER", "SUPER_ADMIN"], built: true },
  { label: "Material Loadings", href: "/loadings", icon: Package, roles: ["MATERIAL_PROVIDER", "SUPER_ADMIN"], built: true },
  { label: "Bills & Pay Orders", href: "/bills", icon: Receipt, roles: ["SUPER_ADMIN", "ADDA_MANAGER", "DUMPER_OWNER", "FUEL_PROVIDER", "MATERIAL_PROVIDER", "CONTRACTOR"], built: true },
  { label: "Receipts", href: "/receipts", icon: FolderOpen, built: true },
  { label: "Contractors", href: "/contractors", icon: Building2, roles: ADMIN, built: true },
  { label: "Addas", href: "/addas", icon: MapPin, roles: ADMIN, built: true },
  { label: "Dumper Owners", href: "/dumper-owners", icon: Users, roles: ["SUPER_ADMIN", "ADDA_MANAGER"], built: true },
  { label: "Dumpers", href: "/dumpers", icon: Truck, roles: TRANSPORT, built: true },
  { label: "Drivers", href: "/drivers", icon: UserCheck, roles: TRANSPORT, built: true },
  { label: "Materials", href: "/materials", icon: Package, roles: ["SUPER_ADMIN", "ADDA_MANAGER"], built: true },
  { label: "Fuel Stations", href: "/fuel-stations", icon: Fuel, roles: ADMIN, built: true },
  { label: "Marketplace", href: "/marketplace", icon: ShoppingCart, roles: ["SUPER_ADMIN", "ADDA_MANAGER", "DUMPER_OWNER", "CONTRACTOR"], built: true },
  { label: "Measurements", href: "/measurements", icon: Scale, roles: ["SUPER_ADMIN", "ADDA_MANAGER"], built: true },
  { label: "Royalty", href: "/royalty", icon: Banknote, roles: ["SUPER_ADMIN", "ADDA_MANAGER"], built: true },
  { label: "Fuel", href: "/fuel", icon: Fuel, roles: ["SUPER_ADMIN", "ADDA_MANAGER"], built: true },
  { label: "Payments", href: "/payments", icon: CreditCard, roles: ["SUPER_ADMIN", "ADDA_MANAGER", "DUMPER_OWNER", "CONTRACTOR"], built: true },
  { label: "Reports", href: "/reports", icon: BarChart3, roles: TRANSPORT, built: true },
  { label: "Audit Log", href: "/audit-logs", icon: History, roles: ADMIN, built: true },
  { label: "Settings", href: "/settings", icon: Settings, roles: ADMIN, built: true },
];

export default function Sidebar() {
  const pathname = usePathname();
  const { user } = useAuth();
  const { collapsed, toggle } = useSidebar();
  const [mobileOpen, setMobileOpen] = useState(false);

  const visibleItems = NAV_ITEMS.filter(
    (item) =>
      item.built !== false &&
      (!item.roles || (user && item.roles.includes(user.role)))
  );

  const SidebarContent = ({
    collapsed = false,
    showToggle = false,
  }: {
    collapsed?: boolean;
    showToggle?: boolean;
  }) => (
    <div className="flex flex-col h-full">
      <div className={cn("py-4 border-b border-white/10 relative", collapsed ? "px-3" : "px-4")}>
        <div className={cn("flex items-center gap-2.5", collapsed && "justify-center")}>
          <div className={cn("flex flex-col items-center shrink-0 bg-[#0B2545]", collapsed && "p-1")}>
            <img src="/logo.png" alt="Jeevay Rana Brothers" className="h-10 w-auto object-contain" />
            {!collapsed && (
              <p className="text-white font-bold text-xs leading-none mt-1 tracking-wide">Jeevay Rana Brothers</p>
            )}
            {collapsed && <OwnerFace className="w-7 h-7 mt-1.5" />}
          </div>
          {!collapsed && <OwnerFace className="w-9 h-9" />}
          {!collapsed && (
            <p className="text-blue-200 text-[11px] leading-snug min-w-0 border-l border-white/10 pl-2.5">
              Stone Suppliers
            </p>
          )}
        </div>
        {showToggle && (
          <button
            type="button"
            onClick={toggle}
            title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            className={cn(
              "absolute top-1/2 -translate-y-1/2 w-5 h-5 flex items-center justify-center rounded-full bg-white/10 text-blue-200 hover:bg-white/20 hover:text-white transition",
              collapsed ? "left-1/2 -translate-x-1/2 -bottom-2 top-auto translate-y-0" : "right-2"
            )}
          >
            {collapsed ? <ChevronsRight className="w-3 h-3" /> : <ChevronsLeft className="w-3 h-3" />}
          </button>
        )}
      </div>

      <nav className={cn("no-scrollbar flex-1 py-3 overflow-y-auto space-y-0.5", collapsed ? "px-2" : "px-2.5")}>
        {visibleItems.map((item) => {
          const isActive =
            pathname === item.href || pathname.startsWith(item.href + "/");
          return (
            <Link
              key={item.href}
              href={item.href}
              onClick={() => setMobileOpen(false)}
              title={collapsed ? item.label : undefined}
              className={cn(
                "flex items-center gap-2.5 py-2.5 rounded-lg text-sm font-medium transition-all",
                collapsed ? "justify-center px-2" : "px-3",
                isActive
                  ? cn("bg-white/15 text-white", !collapsed && "nav-active pl-[8px]")
                  : "text-blue-100 hover:bg-white/10 hover:text-white"
              )}
            >
              <item.icon className="w-4 h-4 flex-shrink-0" />
              {!collapsed && <span className="flex-1">{item.label}</span>}
              {!collapsed && isActive && <ChevronRight className="w-3.5 h-3.5 opacity-60" />}
            </Link>
          );
        })}
      </nav>
      {!collapsed && (
        <div className="px-3 pb-3 pt-1 opacity-80" aria-hidden="true">
          <div className="rounded-lg bg-white/5 overflow-hidden h-16">
            <RoadScene className="w-full h-full" />
          </div>
        </div>
      )}
    </div>
  );

  return (
    <>
      <button
        type="button"
        onClick={() => setMobileOpen(true)}
        className="md:hidden fixed top-4 left-4 z-50 p-2 bg-primary text-white rounded-lg shadow-lg no-print"
      >
        <Menu className="w-5 h-5" />
      </button>

      {mobileOpen && (
        <div
          className="md:hidden fixed inset-0 bg-black/50 z-40"
          onClick={() => setMobileOpen(false)}
        />
      )}

      <div
        className={cn(
          "md:hidden fixed top-0 left-0 h-full w-64 bg-primary z-50 transition-transform duration-300 no-print",
          mobileOpen ? "translate-x-0" : "-translate-x-full"
        )}
      >
        <button
          type="button"
          onClick={() => setMobileOpen(false)}
          className="absolute top-4 right-4 text-white/60 hover:text-white"
        >
          <X className="w-5 h-5" />
        </button>
        <SidebarContent />
      </div>

      {/* Tablet: icon-only rail (768–1024px) */}
      <aside className="hidden md:flex lg:hidden flex-col w-16 bg-primary h-screen fixed left-0 top-0 z-30 no-print">
        <SidebarContent collapsed />
      </aside>

      {/* Desktop: full sidebar, collapsible to icon rail */}
      <aside
        className={cn(
          "hidden lg:flex flex-col bg-primary h-screen fixed left-0 top-0 z-30 no-print transition-[width] duration-200",
          collapsed ? "w-16" : "w-60"
        )}
      >
        <SidebarContent collapsed={collapsed} showToggle />
      </aside>
    </>
  );
}
