"use client";

import { createContext, useCallback, useContext, useEffect, useState, ReactNode } from "react";
import { startUrdu, stopUrdu } from "@/lib/i18n/translator";

export type Lang = "en" | "ur";
const KEY = "hdmc:lang";

const LanguageContext = createContext<{ lang: Lang; setLang: (l: Lang) => void }>({ lang: "en", setLang: () => {} });

export function LanguageProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>("en");

  useEffect(() => {
    try {
      if (localStorage.getItem(KEY) === "ur") setLangState("ur");
    } catch { /* storage blocked — stay in English */ }
  }, []);

  useEffect(() => {
    const html = document.documentElement;
    html.lang = lang;
    html.classList.toggle("lang-ur", lang === "ur");
    if (lang === "ur") startUrdu(); else stopUrdu();
  }, [lang]);

  const setLang = useCallback((l: Lang) => {
    setLangState(l);
    try { localStorage.setItem(KEY, l); } catch { /* ignore */ }
  }, []);

  return <LanguageContext.Provider value={{ lang, setLang }}>{children}</LanguageContext.Provider>;
}

export const useLanguage = () => useContext(LanguageContext);

/** "English | اردو" switch. */
export function LanguageToggle({ className = "" }: { className?: string }) {
  const { lang, setLang } = useLanguage();
  return (
    <div data-no-translate className={`inline-flex rounded-lg border border-gray-300 bg-white overflow-hidden text-xs font-semibold ${className}`}>
      <button type="button" onClick={() => setLang("en")}
        className={`px-2.5 py-1.5 ${lang === "en" ? "bg-primary text-white" : "text-gray-600 hover:bg-gray-50"}`}>EN</button>
      <button type="button" onClick={() => setLang("ur")} lang="ur"
        className={`px-2.5 py-1.5 font-urdu ${lang === "ur" ? "bg-primary text-white" : "text-gray-600 hover:bg-gray-50"}`}>اردو</button>
    </div>
  );
}
