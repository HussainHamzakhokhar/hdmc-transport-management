import type { Metadata } from "next";
import { Inter, Noto_Nastaliq_Urdu } from "next/font/google";
import "./globals.css";
import { AuthProvider } from "@/contexts/AuthContext";
import { ExportJobsProvider } from "@/contexts/ExportJobsContext";
import { QueryProvider } from "@/providers/QueryProvider";
import { LanguageProvider } from "@/contexts/LanguageContext";

const inter = Inter({ subsets: ["latin"], variable: "--font-inter" });
// Urdu script for the اردو option — only downloaded when Urdu text is shown.
const urdu = Noto_Nastaliq_Urdu({ subsets: ["arabic"], weight: ["400", "700"], variable: "--font-urdu", preload: false });

export const metadata: Metadata = {
  title: "HDMC — Hussain Digital Material Carriage Company",
  description: "Digital transportation management system for construction material carriage",
  icons: {
    icon: [{ url: "/logo.png", type: "image/png" }],
    apple: [{ url: "/logo.png", type: "image/png" }],
    shortcut: "/logo.png",
  },
  themeColor: "#0B2545",
  openGraph: {
    title: "HDMC — Hussain Digital Material Carriage Company",
    description: "Digital transportation management system for construction material carriage",
    images: ["/logo.png"],
  },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className={`${inter.className} ${inter.variable} ${urdu.variable}`}>
        <LanguageProvider>
        <QueryProvider>
          <AuthProvider>
            <ExportJobsProvider>
              {children}
            </ExportJobsProvider>
          </AuthProvider>
        </QueryProvider>
        </LanguageProvider>
      </body>
    </html>
  );
}
