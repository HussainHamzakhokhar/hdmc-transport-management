"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import Sidebar from "@/components/layout/Sidebar";
import LiveUpdates from "@/components/layout/LiveUpdates";
import AssistantChat from "@/components/layout/AssistantChat";
import BrandLogo from "@/components/brand/BrandLogo";
import { useAuth } from "@/contexts/AuthContext";
import { SidebarProvider, useSidebar } from "@/contexts/SidebarContext";
import { cn } from "@/lib/utils";
import { ReceiptViewerProvider } from "@/components/shared/ReceiptViewer";
import SiteFooter from "@/components/layout/SiteFooter";

function DashboardShell({ children }: { children: React.ReactNode }) {
  const { collapsed } = useSidebar();
  return (
    <div className="min-h-screen hdmc-shell-bg">
      <Sidebar />
      {/* Main content — offset by the icon rail on tablet, full/collapsed sidebar on desktop */}
      <div
        className={cn(
          "flex flex-col min-h-screen transition-[margin] duration-200",
          "md:ml-16",
          collapsed ? "lg:ml-16" : "lg:ml-60"
        )}
      >
        {children}
        <SiteFooter className="mt-auto pb-20 sm:pb-4" />
      </div>
    </div>
  );
}

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!loading && !user) {
      router.replace("/login");
    }
  }, [user, loading, router]);

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-primary">
        <div className="text-center">
          <BrandLogo size="xl" className="mx-auto mb-4" plated={false} priority />
          <p className="text-white font-semibold">Jeevay Rana Brothers</p>
          <p className="text-blue-200 text-xs mt-1">Stone Suppliers</p>
          <p className="text-blue-200 text-sm mt-2">Loading…</p>
        </div>
      </div>
    );
  }

  if (!user) return null;

  return (
    <SidebarProvider>
      <LiveUpdates />
      <AssistantChat />
      <ReceiptViewerProvider>
        <DashboardShell>{children}</DashboardShell>
      </ReceiptViewerProvider>
    </SidebarProvider>
  );
}
