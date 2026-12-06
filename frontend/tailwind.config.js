/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ["./src/**/*.{js,jsx,ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: {
          950: "#07070A",
          900: "#0A0A0F",
          850: "#0E0E14",
          800: "#111118",
          750: "#14141C",
          700: "#18182200",
          600: "#1E1E2A",
          500: "#252535",
          400: "#2E2E42",
          300: "#3A3A52",
        },
        gold: {
          DEFAULT: "#C9A96E",
          light: "#DFC08C",
          dark: "#A8854A",
          muted: "#8A6E45",
          glow: "rgba(201,169,110,0.15)",
        },
        sapphire: {
          DEFAULT: "#5B8DB8",
          light: "#7AADD4",
          dark: "#3D6E96",
          muted: "#3A5C78",
          glow: "rgba(91,141,184,0.15)",
        },
        violet: {
          DEFAULT: "#8B7EC8",
          light: "#A89EDB",
          dark: "#6B5FA8",
          muted: "#524A82",
          glow: "rgba(139,126,200,0.15)",
        },
        slate: {
          text: "#E8E6E0",
          secondary: "#A0A0B8",
          muted: "#6A6A82",
          ghost: "#3E3E52",
        },
        success: "#4CAF7D",
        error: "#E06B6B",
        warning: "#E0A84A",
      },
      fontFamily: {
        serif: ['"Cormorant Garamond"', "Georgia", "serif"],
        sans: ['"DM Sans"', "sans-serif"],
        mono: ['"DM Mono"', "monospace"],
      },
      fontSize: {
        "2xs": ["0.65rem", { lineHeight: "1rem" }],
      },
      boxShadow: {
        "glow-gold": "0 0 20px rgba(201,169,110,0.15), 0 0 40px rgba(201,169,110,0.05)",
        "glow-sapphire": "0 0 20px rgba(91,141,184,0.15), 0 0 40px rgba(91,141,184,0.05)",
        "glow-violet": "0 0 20px rgba(139,126,200,0.15)",
        card: "0 4px 24px rgba(0,0,0,0.4), 0 1px 4px rgba(0,0,0,0.3)",
        "card-hover": "0 8px 32px rgba(0,0,0,0.5), 0 2px 8px rgba(0,0,0,0.4)",
        inner: "inset 0 1px 0 rgba(255,255,255,0.04)",
      },
      borderColor: {
        DEFAULT: "#2A2A3A",
      },
      backgroundImage: {
        "noise": "url(\"data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='noise'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23noise)' opacity='0.03'/%3E%3C/svg%3E\")",
        "gradient-radial": "radial-gradient(var(--tw-gradient-stops))",
      },
      animation: {
        "fade-in": "fadeIn 0.5s ease-out forwards",
        "fade-up": "fadeUp 0.5s ease-out forwards",
        "slide-in-right": "slideInRight 0.4s ease-out forwards",
        "slide-in-left": "slideInLeft 0.3s ease-out forwards",
        "shimmer": "shimmer 2s infinite linear",
        "pulse-gold": "pulseGold 2s ease-in-out infinite",
        "spin-slow": "spin 3s linear infinite",
        "expand": "expand 0.3s ease-out forwards",
      },
      keyframes: {
        fadeIn: {
          "0%": { opacity: "0" },
          "100%": { opacity: "1" },
        },
        fadeUp: {
          "0%": { opacity: "0", transform: "translateY(12px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
        slideInRight: {
          "0%": { opacity: "0", transform: "translateX(20px)" },
          "100%": { opacity: "1", transform: "translateX(0)" },
        },
        slideInLeft: {
          "0%": { opacity: "0", transform: "translateX(-20px)" },
          "100%": { opacity: "1", transform: "translateX(0)" },
        },
        shimmer: {
          "0%": { backgroundPosition: "-1000px 0" },
          "100%": { backgroundPosition: "1000px 0" },
        },
        pulseGold: {
          "0%, 100%": { opacity: "1" },
          "50%": { opacity: "0.5" },
        },
        expand: {
          "0%": { maxHeight: "0", opacity: "0" },
          "100%": { maxHeight: "600px", opacity: "1" },
        },
      },
      transitionTimingFunction: {
        "spring": "cubic-bezier(0.175, 0.885, 0.32, 1.275)",
        "smooth": "cubic-bezier(0.4, 0, 0.2, 1)",
      },
    },
  },
  plugins: [],
};