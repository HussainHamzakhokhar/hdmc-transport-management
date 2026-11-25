"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { Bell, CheckCheck } from "lucide-react";
import { notificationsApi } from "@/lib/api";
import type { AppNotification } from "@/types";
import { cn } from "@/lib/utils";
import { LIVE_EVENT, type LiveDetail } from "@/lib/live";

function timeAgo(iso: string): string {
  const s = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`;
  return new Date(iso).toLocaleDateString("en-PK", { day: "2-digit", month: "short" });
}

/** In-app notifications: new contracts / offers / allocations / dispatch codes. */
export default function NotificationBell() {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState<AppNotification[]>([]);
  const [unread, setUnread] = useState(0);
  const ref = useRef<HTMLDivElement>(null);

  const load = useCallback(() => {
    notificationsApi
      .list(30)
      .then((r) => {
        setItems(r.items);
        setUnread(r.unread_count);
      })
      .catch(() => {});
  }, []);

  // The live checker (LiveUpdates) reports the unread count every ~20 s;
  // reload the list only when that count or the data changed.
  const unreadRef = useRef(0);
  unreadRef.current = unread;
  useEffect(() => {
    load();
    const onLive = (e: Event) => {
      const d = (e as CustomEvent<LiveDetail>).detail;
      if (d && (d.changed || d.unread_count !== unreadRef.current)) load();
    };
    window.addEventListener(LIVE_EVENT, onLive);
    return () => window.removeEventListener(LIVE_EVENT, onLive);
  }, [load]);

  useEffect(() => {
    function onDoc(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    }
    document.addEventListener("mousedown", onDoc);
    return () => document.removeEventListener("mousedown", onDoc);
  }, []);

  async function openItem(n: AppNotification) {
    setOpen(false);
    if (!n.is_read) {
      await notificationsApi.markRead(n.id).catch(() => {});
      load();
    }
    if (n.link) router.push(n.link);
  }

  async function markAll() {
    await notificationsApi.markAllRead().catch(() => {});
    load();
  }

  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        onClick={() => {
          setOpen((o) => !o);
          if (!open) load();
        }}
        className="relative p-2 rounded-lg text-gray-500 hover:bg-gray-100 hover:text-gray-800"
        aria-label={`Notifications${unread ? ` (${unread} unread)` : ""}`}
      >
        <Bell className="w-5 h-5" />
        {unread > 0 && (
          <span className="absolute -top-0.5 -right-0.5 min-w-[18px] h-[18px] px-1 rounded-full bg-red-600 text-white text-[10px] font-bold flex items-center justify-center">
            {unread > 99 ? "99+" : unread}
          </span>
        )}
      </button>
      {open && (
        <div className="absolute right-0 top-full mt-2 w-[min(22rem,calc(100vw-2rem))] bg-white border border-gray-200 rounded-xl shadow-lg z-50 overflow-hidden">
          <div className="flex items-center justify-between px-4 py-2.5 border-b border-gray-100">
            <p className="text-sm font-semibold text-gray-900">Notifications</p>
            {unread > 0 && (
              <button type="button" onClick={markAll} className="flex items-center gap-1 text-xs text-brand-700 hover:underline">
                <CheckCheck className="w-3.5 h-3.5" /> Mark all read
              </button>
            )}
          </div>
          <ul className="max-h-96 overflow-y-auto divide-y divide-gray-50">
            {items.length === 0 && <li className="px-4 py-6 text-sm text-gray-500 text-center">No notifications yet</li>}
            {items.map((n) => (
              <li key={n.id}>
                <button
                  type="button"
                  onClick={() => openItem(n)}
                  className={cn("w-full text-left px-4 py-3 hover:bg-gray-50", !n.is_read && "bg-brand-50/60")}
                >
                  <p className={cn("text-sm text-gray-900", !n.is_read && "font-semibold")}>{n.title}</p>
                  {n.body && <p className="text-xs text-gray-600 mt-0.5">{n.body}</p>}
                  <p className="text-[11px] text-gray-400 mt-1">{timeAgo(n.created_at)}</p>
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
