"use client";

import { useEffect, useRef, useState } from "react";
import { authApi } from "@/lib/api";

type GoogleId = {
  accounts: {
    id: {
      initialize: (opts: { client_id: string; callback: (r: { credential: string }) => void; ux_mode?: string }) => void;
      renderButton: (el: HTMLElement, opts: Record<string, unknown>) => void;
    };
  };
};

declare global {
  interface Window {
    google?: GoogleId;
    Capacitor?: unknown;
  }
}

/** True inside the Android app's WebView, where Google blocks its sign-in. */
function inAppWebView(): boolean {
  if (typeof window === "undefined") return false;
  return Boolean(window.Capacitor) || /; wv\)/.test(navigator.userAgent);
}

/** "Sign in with Google" (Google Identity Services). Google only proves who
 * the person is — the backend decides whether they have an approved HDMC
 * account. Renders nothing when Google sign-in isn't configured. */
export default function GoogleSignInButton({ onCredential }: { onCredential: (credential: string) => void }) {
  const ref = useRef<HTMLDivElement>(null);
  const [clientId, setClientId] = useState<string | null>(null);
  const cb = useRef(onCredential);
  cb.current = onCredential;

  useEffect(() => {
    if (inAppWebView()) return;
    authApi.config().then((c) => setClientId(c.google_client_id)).catch(() => {});
  }, []);

  useEffect(() => {
    if (!clientId) return;
    const render = () => {
      if (!window.google || !ref.current) return;
      window.google.accounts.id.initialize({ client_id: clientId, callback: (r) => cb.current(r.credential) });
      window.google.accounts.id.renderButton(ref.current, { theme: "outline", size: "large", width: 320, text: "continue_with" });
    };
    if (window.google) {
      render();
      return;
    }
    const script = document.createElement("script");
    script.src = "https://accounts.google.com/gsi/client";
    script.async = true;
    script.onload = render;
    document.head.appendChild(script);
  }, [clientId]);

  if (!clientId) return null;
  return (
    <div className="space-y-3">
      <div className="flex items-center gap-3 text-xs text-gray-400">
        <span className="flex-1 h-px bg-gray-200" /> or <span className="flex-1 h-px bg-gray-200" />
      </div>
      <div ref={ref} className="flex justify-center" />
    </div>
  );
}
