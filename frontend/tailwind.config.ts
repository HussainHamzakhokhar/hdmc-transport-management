import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        primary: {
          DEFAULT: "#0B2545",
          light: "#13395E",
          dark: "#081B33",
        },
        accent: {
          DEFAULT: "#F2A93B",
          hover: "#D98F1F",
          400: "#F2A93B",
          500: "#F2A93B",
          600: "#D98F1F",
        },
        brand: {
          50: "#e8eef5",
          100: "#c5d4e8",
          200: "#9fb8d9",
          300: "#789cc9",
          400: "#5a87bd",
          500: "#3d72b1",
          600: "#2d649f",
          700: "#1a5288",
          800: "#13395E",
          900: "#0B2545",
          950: "#081B33",
        },
        sidebar: "#0B2545",
        success: "#12B76A",
        warning: "#F79009",
        danger: "#D92D20",
        info: "#2E90FA",
      },
      fontFamily: {
        sans: ["Inter", "ui-sans-serif", "system-ui", "sans-serif"],
      },
      // Every card in the app uses rounded-xl/rounded-2xl — tightening the
      // scale here (rather than editing 35+ call sites) makes the whole UI
      // read as sharper/more structural instead of the soft, heavily-
      // rounded "AI generated" look.
      borderRadius: {
        lg: "0.3rem",
        xl: "0.375rem",
        "2xl": "0.5rem",
        "3xl": "0.625rem",
      },
      boxShadow: {
        card: "0 1px 3px 0 rgb(15 23 42 / 0.12), 0 4px 8px -2px rgb(15 23 42 / 0.10)",
        "card-hover": "0 12px 24px -6px rgb(15 23 42 / 0.22), 0 6px 12px -4px rgb(15 23 42 / 0.16)",
      },
    },
  },
  plugins: [],
};
export default config;
