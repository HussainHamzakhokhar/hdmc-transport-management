"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { login, setAccessToken, saveUser } from "@/lib/auth";
import { authApi } from "@/lib/api";
import GoogleSignInButton from "@/components/brand/GoogleSignInButton";
import { useAuth } from "@/contexts/AuthContext";
import AuthSplitLayout from "@/components/brand/AuthSplitLayout";

export default function LoginPage() {
  const router = useRouter();
  const { setUser } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function doLogin(loginEmail: string, loginPassword: string) {
    const user = await login(loginEmail, loginPassword);
    setUser(user);
    router.push("/dashboard");
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      await doLogin(email, password);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Login failed");
    } finally {
      setLoading(false);
    }
  }

  async function handleGoogle(credential: string) {
    setError(null);
    setLoading(true);
    try {
      const res = await authApi.google(credential);
      if (res.status === "registration_required") {
        // Verified Google identity, but no Jeevay Rana Brothers account yet → access request form.
        sessionStorage.setItem(
          "hdmc_google_signup",
          JSON.stringify({ token: res.signup_token, email: res.email, full_name: res.full_name })
        );
        router.push("/register?google=1");
        return;
      }
      setAccessToken(res.access_token!);
      const me = await authApi.me();
      saveUser(me);
      setUser(me);
      router.push("/dashboard");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Google sign-in failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <AuthSplitLayout>
      <form onSubmit={handleSubmit} className="space-y-5">
        <h2 className="text-xl font-semibold text-gray-800 text-center">Sign In</h2>

        {error && (
          <div className="bg-red-50 border border-red-200 rounded-lg p-3 text-sm text-red-700">
            {error}
          </div>
        )}

        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1.5">
            Email Address
          </label>
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@example.com"
            className="w-full px-4 py-2.5 border border-gray-300 rounded-lg text-sm
                       focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-transparent
                       placeholder:text-gray-400 transition"
          />
        </div>

        <div>
          <div className="flex items-center justify-between mb-1.5">
            <label className="block text-sm font-medium text-gray-700">
              Password
            </label>
            <Link href="/forgot-password" className="text-xs font-medium text-brand-700 hover:underline">
              Forgot password?
            </Link>
          </div>
          <input
            type="password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="••••••••"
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
          {loading ? "Signing in…" : "Sign In"}
        </button>

        <GoogleSignInButton onCredential={handleGoogle} />

        <p className="text-center text-sm text-gray-500">
          New to Jeevay Rana Brothers (contractor, adda, dumper owner, driver, pump or material source)?{" "}
          <Link href="/register" className="font-medium text-brand-700 hover:underline">
            Request access
          </Link>
        </p>

      </form>
    </AuthSplitLayout>
  );
}
