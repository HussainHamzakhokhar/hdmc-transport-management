/** @type {import('next').NextConfig} */

const API = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");
const GOOGLE = "https://accounts.google.com";

// What the browser may load, and from where. Anything else — a script
// injected by an attacker, a page framing ours to trick clicks — is blocked.
const csp = [
  "default-src 'self'",
  // Next.js needs inline bootstrap scripts; outside scripts only from Google sign-in.
  `script-src 'self' 'unsafe-inline' ${GOOGLE}/gsi/client`,
  `style-src 'self' 'unsafe-inline' https://fonts.googleapis.com ${GOOGLE}/gsi/style`,
  "font-src 'self' data: https://fonts.gstatic.com",
  "img-src 'self' data: blob: https:",
  `connect-src 'self' ${API} ${GOOGLE}/gsi/ https://res.cloudinary.com https://api.cloudinary.com`,
  `frame-src ${GOOGLE}/gsi/ blob:`, // blob: = PDF receipt preview
  "frame-ancestors 'none'",
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "upgrade-insecure-requests",
].join("; ");

const securityHeaders = [
  { key: "Content-Security-Policy", value: csp },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "Strict-Transport-Security", value: "max-age=63072000; includeSubDomains" },
  // Google sign-in opens a popup that must be able to report back.
  { key: "Cross-Origin-Opener-Policy", value: "same-origin-allow-popups" },
  { key: "Permissions-Policy", value: "camera=(self), microphone=(), geolocation=(), payment=(), usb=()" },
];

const nextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  async headers() {
    // Dev server needs eval for hot reload — only lock down real builds.
    if (process.env.NODE_ENV !== "production") return [];
    return [{ source: "/:path*", headers: securityHeaders }];
  },
};

module.exports = nextConfig;
