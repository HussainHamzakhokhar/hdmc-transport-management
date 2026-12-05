"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { authApi } from "@/lib/api";
import AuthSplitLayout from "@/components/brand/AuthSplitLayout";
import { ROLE_LABELS, type UserRole } from "@/types";
import { PASSWORD_HINT, PASSWORD_PROPS, PHONE_PROPS, passwordProblem } from "@/lib/validation";

const inputClass =
  "w-full px-4 py-2.5 border border-gray-300 rounded-lg text-sm " +
  "focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-transparent " +
  "placeholder:text-gray-400 transition";

const SIGNUP_ROLES: { role: UserRole; org: string; hint: string }[] = [
  { role: "CONTRACTOR", org: "Company name", hint: "I need dumpers to carry material to my site" },
  { role: "ADDA_MANAGER", org: "Adda name", hint: "I run an adda with a fleet of dumpers" },
  { role: "DUMPER_OWNER", org: "Business name (optional)", hint: "I own one or more dumpers" },
  { role: "DRIVER", org: "Dumper owner I drive for", hint: "I drive a dumper" },
  { role: "FUEL_PROVIDER", org: "Pump name", hint: "I run a diesel / petrol pump" },
  { role: "MATERIAL_PROVIDER", org: "Plant / source name", hint: "Crush plant, sand, bricks, soil…" },
];

type GoogleSignup = { token: string; email: string; full_name: string };

export default function RegisterPage() {
  const [form, setForm] = useState({
    full_name: "", company_name: "", email: "", phone: "", password: "", confirm: "",
    requested_role: "CONTRACTOR" as UserRole, details: "",
  });
  const [google, setGoogle] = useState<GoogleSignup | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [done, setDone] = useState(false);
  const [verifyEmail, setVerifyEmail] = useState<string | null>(null);
  const [code, setCode] = useState("");
  const [info, setInfo] = useState<string | null>(null);

  useEffect(() => {
    if (!new URLSearchParams(window.location.search).get("google")) return;
    try {
      const raw = sessionStorage.getItem("hdmc_google_signup");
      if (raw) {
        const g = JSON.parse(raw) as GoogleSignup;
        setGoogle(g);
        setForm((f) => ({ ...f, full_name: g.full_name ?? "", email: g.email ?? "" }));
      }
    } catch {
      /* ignore */
    }
  }, []);

  const roleInfo = SIGNUP_ROLES.find((r) => r.role === form.requested_role)!;

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    if (!google) {
      if (form.password !== form.confirm) {
        setError("Passwords do not match");
        return;
      }
      const problem = passwordProblem(form.password, form.email, form.full_name);
      if (problem) {
        setError(problem);
        return;
      }
    }
    setLoading(true);
    try {
      const res = await authApi.register({
        full_name: form.full_name,
        company_name: form.company_name || undefined,
        email: google ? undefined : form.email,
        phone: form.phone || undefined,
        password: google ? undefined : form.password,
        requested_role: form.requested_role,
        details: form.details || undefined,
        google_signup_token: google?.token,
      });
      sessionStorage.removeItem("hdmc_google_signup");
      if (res?.verification_required) setVerifyEmail(res.email ?? form.email);
      else setDone(true);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Registration failed");
    } finally {
      setLoading(false);
    }
  }

  async function submitCode(e: React.FormEvent) {
    e.preventDefault();
    if (!verifyEmail) return;
    setError(null);
    setLoading(true);
    try {
      await authApi.verifyEmail(verifyEmail, code.trim());
      setVerifyEmail(null);
      setDone(true);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Verification failed");
    } finally {
      setLoading(false);
    }
  }

  async function resend() {
    if (!verifyEmail) return;
    setError(null);
    try {
      await authApi.resendCode(verifyEmail);
      setInfo("A new code was sent. Check your inbox (and the Spam folder).");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Could not send a new code");
    }
  }

  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) =>
    setForm((f) => ({ ...f, [k]: e.target.value }));

  return (
    <AuthSplitLayout>
      {verifyEmail ? (
        <form onSubmit={submitCode} className="space-y-4 text-center">
          <h2 className="text-xl font-semibold text-gray-800">Check your email</h2>
          <p className="text-sm text-gray-600">
            We sent a 6-digit code to <strong>{verifyEmail}</strong>. Type it below to confirm the email is yours.
          </p>
          <input
            value={code}
            onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
            inputMode="numeric" autoComplete="one-time-code" required minLength={6} maxLength={6} pattern="[0-9]{6}"
            placeholder="••••••"
            className="w-48 mx-auto block text-center text-3xl tracking-[0.5em] font-mono px-3 py-3 border-2 border-brand-300 rounded-xl focus:outline-none focus:ring-2 focus:ring-brand-500"
          />
          {error && <p className="text-sm text-red-600">{error}</p>}
          {info && <p className="text-sm text-emerald-700">{info}</p>}
          <button type="submit" disabled={loading || code.length !== 6}
            className="w-full py-2.5 rounded-lg bg-brand-600 text-white font-semibold disabled:opacity-50">
            {loading ? "Checking…" : "Verify Email"}
          </button>
          <button type="button" onClick={resend} className="text-sm text-brand-700 hover:underline">Send a new code</button>
        </form>
      ) : done ? (
        <div className="space-y-4 text-center">
          <p className="text-sm text-gray-700">
            Your request to join as <strong>{ROLE_LABELS[form.requested_role]}</strong> has been sent. The Jeevay Rana Brothers administrator
            will review it, link your account and approve access. You can sign in after approval.
          </p>
          <Link href="/login" className="inline-block text-sm font-medium text-brand-700 hover:underline">
            Back to Sign In
          </Link>
        </div>
      ) : (
        <form onSubmit={handleSubmit} className="space-y-4">
          <h2 className="text-xl font-semibold text-gray-800 text-center">Request Access to Jeevay Rana Brothers</h2>
          {google && (
            <p className="text-sm text-emerald-800 bg-emerald-50 border border-emerald-200 rounded-lg p-2 text-center">
              Google account verified: <strong>{google.email}</strong>. Tell us who you are — Jeevay Rana Brothers approves every account.
            </p>
          )}

          {error && (
            <div className="bg-red-50 border border-red-200 rounded-lg p-3 text-sm text-red-700">{error}</div>
          )}

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1.5">I am a *</label>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
              {SIGNUP_ROLES.map((r) => (
                <label key={r.role}
                  className={`flex items-start gap-2 p-2.5 border rounded-lg cursor-pointer text-sm ${form.requested_role === r.role ? "border-brand-500 bg-brand-50" : "border-gray-200"}`}>
                  <input type="radio" name="role" className="mt-0.5" checked={form.requested_role === r.role}
                    onChange={() => setForm((f) => ({ ...f, requested_role: r.role }))} />
                  <span>
                    <span className="block font-medium text-gray-900">{ROLE_LABELS[r.role]}</span>
                    <span className="block text-xs text-gray-500">{r.hint}</span>
                  </span>
                </label>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1.5">Full Name *</label>
              <input type="text" required minLength={2} maxLength={120} value={form.full_name} onChange={set("full_name")} placeholder="Your name" className={inputClass} />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1.5">{roleInfo.org}</label>
              <input type="text" value={form.company_name} onChange={set("company_name")} className={inputClass} />
            </div>
            {!google && (
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1.5">Email *</label>
                <input type="email" required value={form.email} onChange={set("email")} placeholder="you@example.com" className={inputClass} />
              </div>
            )}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1.5">Phone</label>
              <input {...PHONE_PROPS} value={form.phone} onChange={set("phone")} className={inputClass} />
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1.5">City / location / other details</label>
            <textarea value={form.details} onChange={set("details")} rows={2} className={inputClass}
              placeholder={form.requested_role === "DUMPER_OWNER" || form.requested_role === "ADDA_MANAGER" ? "e.g. Sargodha, 6 dumpers" : "e.g. city, CNIC"} />
          </div>

          {!google && <p className="text-xs text-gray-500 -mb-2">{PASSWORD_HINT} Each email can be used for only one account.</p>}
          {!google && (
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1.5">Password *</label>
                <input {...PASSWORD_PROPS} required value={form.password} onChange={set("password")} placeholder="Letters + numbers, 8+" className={inputClass} />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1.5">Confirm *</label>
                <input type="password" required minLength={8} maxLength={72} value={form.confirm} onChange={set("confirm")} placeholder="Re-enter password" className={inputClass} />
              </div>
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="w-full py-3 px-4 bg-brand-700 hover:bg-brand-800 text-white font-semibold
                       rounded-lg transition disabled:opacity-60 disabled:cursor-not-allowed
                       focus:outline-none focus:ring-2 focus:ring-brand-500 focus:ring-offset-2"
          >
            {loading ? "Submitting…" : "Send Request"}
          </button>

          <p className="text-center text-sm text-gray-500">
            Already approved?{" "}
            <Link href="/login" className="font-medium text-brand-700 hover:underline">Sign In</Link>
          </p>
        </form>
      )}
    </AuthSplitLayout>
  );
}
