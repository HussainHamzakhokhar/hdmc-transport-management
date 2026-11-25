/**
 * Auth helpers — access token in memory/sessionStorage; refresh via httpOnly cookie.
 */
import { authApi } from "./api";
import type { User } from "@/types";

const TOKEN_KEY = "hdmc_access_token";
const USER_KEY = "hdmc_user";

let memoryToken: string | null = null;

export function setAccessToken(token: string | null): void {
  memoryToken = token;
  if (typeof window === "undefined") return;
  if (token) {
    sessionStorage.setItem(TOKEN_KEY, token);
  } else {
    sessionStorage.removeItem(TOKEN_KEY);
  }
}

export function getAccessToken(): string | null {
  if (memoryToken) return memoryToken;
  if (typeof window === "undefined") return null;
  const stored = sessionStorage.getItem(TOKEN_KEY);
  if (stored) memoryToken = stored;
  return stored;
}

export function saveUser(user: User): void {
  if (typeof window === "undefined") return;
  sessionStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearSession(): void {
  memoryToken = null;
  if (typeof window === "undefined") return;
  sessionStorage.removeItem(TOKEN_KEY);
  sessionStorage.removeItem(USER_KEY);
  localStorage.removeItem("hdmc_token");
  localStorage.removeItem("hdmc_user");
  // chatbot conversations stay private to the person who signed out
  Object.keys(sessionStorage).filter((k) => k.startsWith("hdmc_chat_")).forEach((k) => sessionStorage.removeItem(k));
}

export function getStoredUser(): User | null {
  if (typeof window === "undefined") return null;
  const raw = sessionStorage.getItem(USER_KEY) ?? localStorage.getItem("hdmc_user");
  if (!raw) return null;
  try {
    return JSON.parse(raw) as User;
  } catch {
    return null;
  }
}

/** @deprecated use getAccessToken */
export function getStoredToken(): string | null {
  return getAccessToken();
}

export async function login(email: string, password: string): Promise<User> {
  const { access_token } = await authApi.login(email, password);
  setAccessToken(access_token);
  const user = await authApi.me();
  saveUser(user);
  return user;
}

export async function refreshSession(): Promise<string | null> {
  try {
    const { access_token } = await authApi.refresh();
    setAccessToken(access_token);
    return access_token;
  } catch {
    clearSession();
    return null;
  }
}

export async function logout(): Promise<void> {
  try {
    await authApi.logout();
  } catch {
    /* ignore */
  }
  clearSession();
  if (typeof window !== "undefined") {
    window.location.href = "/login";
  }
}

export function isAuthenticated(): boolean {
  return Boolean(getAccessToken());
}
