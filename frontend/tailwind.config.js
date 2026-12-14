/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        bg:      "rgb(var(--bg) / <alpha-value>)",
        card:    "rgb(var(--card) / <alpha-value>)",
        border:  "rgb(var(--border) / <alpha-value>)",
        accent:  "rgb(var(--accent) / <alpha-value>)",
        surface: "rgb(var(--surface) / <alpha-value>)",
      },
      fontFamily: {
        serif: ["Georgia", "serif"],
        sans:  ["Segoe UI", "system-ui", "sans-serif"],
        mono:  ["Consolas", "monospace"],
      },
    },
  },
  plugins: [],
};