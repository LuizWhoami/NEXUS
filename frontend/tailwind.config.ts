import type { Config } from "tailwindcss";

export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        nexus: {
          void: "#06080C",
          obsidian: "#0B0E14",
          graphite: "#111620",
          slate: "#18202E",
          border: "#222C3D",
          emerald: "#10B981",
          emeraldBright: "#34D399",
          emeraldDim: "#059669",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "SFMono-Regular", "monospace"],
      },
      boxShadow: {
        glow: "0 0 24px -4px rgba(16, 185, 129, 0.22)",
      },
    },
  },
  plugins: [],
} satisfies Config;
