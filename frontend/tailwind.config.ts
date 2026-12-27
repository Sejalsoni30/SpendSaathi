import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: "class",
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: ["var(--font-plus-jakarta)", "system-ui", "sans-serif"],
        mono: ["var(--font-jetbrains-mono)", "ui-monospace", "monospace"],
      },
      colors: {
        brand: {
          50: "#eefbf5",
          100: "#d6f5e5",
          500: "#109868",
          600: "#0b7b54",
          700: "#096244",
        },
        saffron: {
          500: "#e67e22",
          600: "#c96612",
        },
      },
    },
  },
  plugins: [],
};

export default config;
