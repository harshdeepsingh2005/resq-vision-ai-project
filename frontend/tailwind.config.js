/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        navy: {
          950: "#060B16",
          900: "#0A1120",
          850: "#0F192D",
          800: "#142038",
          700: "#223352",
        },
        incident: {
          DEFAULT: "#EA580C",
          bright: "#F97316",
          critical: "#EF4444",
        },
        epistemic: {
          verified: "#22C55E",
          inferred: "#F59E0B",
          conflicting: "#EF4444",
          unverified: "#94A3B8",
        },
      },
      fontFamily: {
        sans: ['"Inter"', "-apple-system", "BlinkMacSystemFont", '"Segoe UI"', "sans-serif"],
        mono: ['"JetBrains Mono"', "ui-monospace", "SFMono-Regular", "Menlo", "monospace"],
      },
    },
  },
  plugins: [],
};
