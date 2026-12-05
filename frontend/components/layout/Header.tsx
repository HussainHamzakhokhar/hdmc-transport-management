"use client";

import { Search, Settings, LogOut, User as UserIcon } from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import NotificationBell from "@/components/layout/NotificationBell";
import SceneStrip from "@/components/layout/SceneStrip";
import OwnerFace from "@/components/brand/OwnerFace";
import { LanguageToggle } from "@/contexts/LanguageContext";
import { ROLE_LABELS } from "@/types";

interface HeaderProps {
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
  search?: string;
  onSearchChange?: (value: string) => void;
  searchPlaceholder?: string;
}

export default function Header({
  title, subtitle, actions, search, onSearchChange, searchPlaceholder = "Search…",
}: HeaderProps) {
  const { user, logout } = useAuth();
  const [searchTerm, setSearchTerm] = useState(search ?? "");
  const [profileOpen, setProfileOpen] = useState(false);
  const profileRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    setSearchTerm(search ?? "");
  }, [search]);

  useEffect(() => {
    if (!onSearchChange) return;
    const t = setTimeout(() => {
      if (searchTerm !== (search ?? "")) onSearchChange(searchTerm);
    }, 300);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchTerm]);

  useEffect(() => {
    function onDocClick(e: MouseEvent) {
      if (profileRef.current && !profileRef.current.contains(e.target as Node)) {
        setProfileOpen(false);
      }
    }
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, []);

  return (
    <>
    <header className="no-print bg-white border-b border-gray-200 pl-14 pr-3 sm:pr-6 py-4 md:px-6 flex items-center gap-2 sm:gap-4 sticky top-0 z-20">
      <div className="flex items-center gap-1.5 md:hidden shrink-0">
        <div className="bg-[#0B2545] rounded-lg p-0.5">
          <img src="/logo.png" alt="Jeevay Rana Brothers" className="h-9 w-auto object-contain" />
        </div>
        <OwnerFace className="w-7 h-7 ring-gray-200" />
      </div>
      <div className="flex-1 min-w-0">
        <h1 className="text-base sm:text-xl font-bold text-gray-900 truncate">{title}</h1>
        {subtitle && <p className="text-xs sm:text-sm text-gray-500 mt-0.5 truncate">{subtitle}</p>}
      </div>

      {onSearchChange && (
        <div className="hidden md:block relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
          <input
            type="text"
            placeholder={searchPlaceholder}
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="pl-9 pr-4 py-2 text-sm border border-gray-200 rounded-lg
                       focus:outline-none focus:ring-2 focus:ring-primary w-72
                       placeholder:text-gray-400"
          />
        </div>
      )}

      {actions && <div className="flex flex-wrap items-center justify-end gap-2">{actions}</div>}

      <LanguageToggle />
      <NotificationBell />

      <div ref={profileRef} className="relative pl-3 ml-1 border-l border-gray-200">
        <button
          type="button"
          onClick={() => setProfileOpen((o) => !o)}
          className="flex items-center justify-center w-8 h-8 bg-primary rounded-full hover:ring-2 hover:ring-brand-200 transition"
          aria-label="Account menu"
        >
          <span className="text-white text-xs font-bold">
            {user?.full_name?.charAt(0)?.toUpperCase() ?? "U"}
          </span>
        </button>
        {profileOpen && (
          <div className="absolute top-full right-0 mt-2 w-64 bg-white border border-gray-300 rounded-lg shadow-lg z-50 overflow-hidden">
            <div className="px-4 py-3 border-b border-gray-100 flex items-center gap-3">
              <div className="w-9 h-9 bg-primary rounded-full flex items-center justify-center flex-shrink-0">
                <UserIcon className="w-4 h-4 text-white" />
              </div>
              <div className="min-w-0">
                <p className="text-sm font-semibold text-gray-900 truncate">{user?.full_name}</p>
                <p className="text-xs text-gray-500 truncate">{user?.email}</p>
                <p className="text-[11px] text-gray-400 mt-0.5">{user?.role ? ROLE_LABELS[user.role] : ""}</p>
                {user?.profile && <p className="text-[11px] text-brand-700 truncate">{user.profile.name}</p>}
              </div>
            </div>
            <div className="py-1">
              {user?.role === "SUPER_ADMIN" && (
                <Link
                  href="/settings"
                  onClick={() => setProfileOpen(false)}
                  className="flex items-center gap-2.5 px-4 py-2 text-sm text-gray-700 hover:bg-gray-50"
                >
                  <Settings className="w-4 h-4 text-gray-400" />
                  Settings
                </Link>
              )}
              <button
                type="button"
                onClick={() => {
                  setProfileOpen(false);
                  logout();
                }}
                className="flex items-center gap-2.5 w-full px-4 py-2 text-sm text-red-600 hover:bg-red-50"
              >
                <LogOut className="w-4 h-4" />
                Sign Out
              </button>
            </div>
          </div>
        )}
      </div>
    </header>
    <SceneStrip />
    </>
  );
}
