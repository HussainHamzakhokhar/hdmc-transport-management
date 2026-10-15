"use client";

import { useState } from "react";
import Link from "next/link";
import { authApi } from "@/lib/api";
import AuthSplitLayout from "@/components/brand/AuthSplitLayout";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [sent, setSent] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      await authApi.forgotPassword(email);
      setSent(true);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to send reset link");
    } finally {
      setLoading(false);
    }
  }

  return (
    <AuthSplitLayout>
      {sent ? (
        <div className="space-y-4 text-center">
          <p className="text-sm text-gray-700">
            If an account exists for <strong>{email}</strong>, a password reset link has
            been sent. Check with your administrator if you don&apos;t receive it.
          </p>
          <Link href="/login" className="inline-block text-sm font-medium text-brand-700 hover:underline">
            Back to Sign In
          </Link>
        </div>
      ) : (
        <form onSubmit={handleSubmit} className="space-y-5">
          <h2 className="text-xl font-semibold text-gray-800 text-center">Forgot Password</h2>
          <p className="text-sm text-gray-500 text-center">
            Enter your email and we&apos;ll send you a reset link.
          </p>

          {error && (
            <div className="bg-red-50 border border-red-200 rounded-lg p-3 text-sm text-red-700">
              {error}
            </div>
          )}

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1.5">Email Address</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@hdmc.pk"
              className="w-full px-4 py-2.5 border border-gray-300 rounded-lg text-sm
                         focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-transparent
                         placeholder:text-gray-400 transition"
            />
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full py-3 px-4 bg-brand-700 hover:bg-brand-800 text-white font-semibold
                       rounded-lg transition disabled:opacity-60 disabled:cursor-not-allowed
                       focus:outline-none focus:ring-2 focus:ring-brand-500 focus:ring-offset-2"
          >
            {loading ? "Sending…" : "Send Reset Link"}
          </button>

          <p className="text-center text-sm text-gray-500">
            <Link href="/login" className="font-medium text-brand-700 hover:underline">
              Back to Sign In
            </Link>
          </p>
        </form>
      )}
    </AuthSplitLayout>
  );
}
