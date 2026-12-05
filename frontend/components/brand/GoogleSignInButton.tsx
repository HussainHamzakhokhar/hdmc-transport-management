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

/** Native Google sign-in in the Android app (@capgo/capacitor-social-login). */
type NativeSocialLogin = {
  initialize: (opts: { google: { webClientId: string; skipAuthOnlyAuthorizationAfterSignIn?: boolean } }) => Promise<void>;
  login: (opts: { provider: "google"; options: Record<string, never> }) => Promise<{
    result: { idToken?: string | null };
  }>;
};

declare global {
  interface Window {
    google?: GoogleId;
    Capacitor?: { Plugins?: { SocialLogin?: NativeSocialLogin } };
  }
}

/** True inside the Android app's WebView, where Google blocks its web sign-in. */
function inAppWebView(): boolean {
  if (typeof window === "undefined") return false;
  return Boolean(window.Capacitor) || /; wv\)/.test(navigator.userAgent);
}

/** The app's native Google sign-in, if this app version has it (v1.2+). */
function nativeGoogle(): NativeSocialLogin | null {
  if (typeof window === "undefined") return null;
  return window.Capacitor?.Plugins?.SocialLogin ?? null;
}

function GoogleMark() {
  return (
    <svg viewBox="0 0 48 48" className="w-5 h-5" aria-hidden="true">
      <path fill="#FFC107" d="M43.6 20.5H42V20H24v8h11.3C33.7 32.7 29.2 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.4-.4-3.5z"/>
      <path fill="#FF3D00" d="M6.3 14.7l6.6 4.8C14.7 15.1 19 12 24 12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 16.3 4 9.7 8.3 6.3 14.7z"/>
      <path fill="#4CAF50" d="M24 44c5.2 0 9.9-2 13.4-5.2l-6.2-5.2C29.2 35.1 26.7 36 24 36c-5.2 0-9.6-3.3-11.3-7.9l-6.5 5C9.5 39.6 16.2 44 24 44z"/>
      <path fill="#1976D2" d="M43.6 20.5H42V20H24v8h11.3c-.8 2.2-2.2 4.2-4.1 5.6l6.2 5.2C37 39.2 44 34 44 24c0-1.3-.1-2.4-.4-3.5z"/>
    </svg>
  );
}

/** "Sign in with Google" (Google Identity Services). Google only proves who
 * the person is — the backend decides whether they have an approved Jeevay Rana Brothers
 * account. Renders nothing when Google sign-in isn't configured. */
export default function GoogleSignInButton({ onCredential }: { onCredential: (credential: string) => void }) {
  const ref = useRef<HTMLDivElement>(null);
  const [clientId, setClientId] = useState<string | null>(null);
  const cb = useRef(onCredential);
  cb.current = onCredential;

  // Inside the app: native sign-in when available, otherwise no button
  // (older app versions — Google blocks web sign-in in a WebView).
  const [native, setNative] = useState<NativeSocialLogin | null>(null);
  const [nativeBusy, setNativeBusy] = useState(false);
  const [nativeError, setNativeError] = useState<string | null>(null);

  useEffect(() => {
    const n = nativeGoogle();
    if (inAppWebView() && !n) return;
    setNative(n);
    authApi.config().then((c) => setClientId(c.google_client_id)).catch(() => {});
  }, []);

  async function nativeSignIn() {
    if (!native || !clientId) return;
    setNativeBusy(true);
    setNativeError(null);
    try {
      await native.initialize({ google: { webClientId: clientId, skipAuthOnlyAuthorizationAfterSignIn: true } });
      const res = await native.login({ provider: "google", options: {} });
      if (res.result?.idToken) cb.current(res.result.idToken);
      else setNativeError("Google sign-in did not complete. Please try again.");
    } catch (e) {
      const msg = e instanceof Error ? e.message : String(e);
      // Closing Google's sheet isn't an error worth showing.
      if (!/cancel/i.test(msg)) setNativeError("Google sign-in failed. Make sure a Google account is added on this phone.");
    } finally {
      setNativeBusy(false);
    }
  }

  useEffect(() => {
    if (!clientId || native) return;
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
  }, [clientId, native]);

  if (!clientId) return null;
  return (
    <div className="space-y-3">
      <div className="flex items-center gap-3 text-xs text-gray-400">
        <span className="flex-1 h-px bg-gray-200" /> or <span className="flex-1 h-px bg-gray-200" />
      </div>
      {native ? (
        <div className="space-y-2">
          <button
            type="button"
            onClick={nativeSignIn}
            disabled={nativeBusy}
            className="w-full h-11 flex items-center justify-center gap-3 rounded-lg border border-gray-300 bg-white text-sm font-medium text-gray-700 hover:bg-gray-50 disabled:opacity-60"
          >
            <GoogleMark />
            {nativeBusy ? "Opening Google…" : "Continue with Google"}
          </button>
          {nativeError && <p className="text-xs text-red-600 text-center">{nativeError}</p>}
        </div>
      ) : (
        <div ref={ref} className="flex justify-center" />
      )}
    </div>
  );
}
