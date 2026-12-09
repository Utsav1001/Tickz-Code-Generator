/** @type {import('tailwindcss').Config} */
export default {
  darkMode: ["class"],
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "-apple-system", "BlinkMacSystemFont", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "SFMono-Regular", "monospace"],
      },
      colors: {
        border: "hsl(var(--border, 217 33% 17%))",
        input: "hsl(var(--input, 217 33% 17%))",
        ring: "hsl(var(--ring, 199 89% 48%))",
        background: "hsl(var(--background, 222 47% 7%))",
        foreground: "hsl(var(--foreground, 210 40% 98%))",
        primary: {
          DEFAULT: "hsl(var(--primary, 199 89% 48%))",
          foreground: "hsl(var(--primary-foreground, 222 47% 11%))",
        },
        secondary: {
          DEFAULT: "hsl(var(--secondary, 217 33% 17%))",
          foreground: "hsl(var(--secondary-foreground, 210 40% 98%))",
        },
        muted: {
          DEFAULT: "hsl(var(--muted, 217 33% 17%))",
          foreground: "hsl(var(--muted-foreground, 215 20% 65%))",
        },
        accent: {
          DEFAULT: "hsl(var(--accent, 217 33% 17%))",
          foreground: "hsl(var(--accent-foreground, 210 40% 98%))",
        },
        card: {
          DEFAULT: "hsl(var(--card, 222 40% 12%))",
          foreground: "hsl(var(--card-foreground, 210 40% 98%))",
        },
      },
      borderRadius: {
        lg: "var(--radius, 0.75rem)",
        md: "calc(var(--radius, 0.75rem) - 2px)",
        sm: "calc(var(--radius, 0.75rem) - 4px)",
      },
      animation: {
        "shimmer-slide": "shimmer-slide var(--speed) ease-in-out infinite alternate",
        "spin-around": "spin-around calc(var(--speed) * 2) infinite linear",
        "border-beam": "border-beam calc(var(--duration)*1s) infinite linear",
        "pulse-slow": "pulse 3s cubic-bezier(0.4, 0, 0.6, 1) infinite",
        "pulse": "pulse var(--duration, 1.5s) ease-out infinite",
        "pulse-ripple": "pulse-ripple var(--duration, 1.5s) cubic-bezier(0.16, 1, 0.3, 1) infinite",
        "gradient": "gradient 8s linear infinite",
      },
      keyframes: {
        "shimmer-slide": {
          to: {
            transform: "translate(calc(100cqw - 100%), 0)",
          },
        },
        "spin-around": {
          "0%": {
            transform: "translateZ(0) rotate(0)",
          },
          "15%, 35%": {
            transform: "translateZ(0) rotate(90deg)",
          },
          "65%, 85%": {
            transform: "translateZ(0) rotate(270deg)",
          },
          "100%": {
            transform: "translateZ(0) rotate(360deg)",
          },
        },
        "border-beam": {
          "100%": {
            "offset-distance": "100%",
          },
        },
        gradient: {
          to: {
            backgroundPosition: "var(--bg-size) 0",
          },
        },
        pulse: {
          "0%, 100%": {
            boxShadow: "0 0 0 0 var(--pulse-color, rgba(14, 165, 233, 0.5))",
          },
          "50%": {
            boxShadow: "0 0 0 var(--distance, 8px) var(--pulse-color, rgba(14, 165, 233, 0.5))",
          },
        },
        "pulse-ripple": {
          "0%": {
            boxShadow: "0 0 0 0 var(--pulse-color, rgba(14, 165, 233, 0.8))",
          },
          "100%": {
            boxShadow: "0 0 0 var(--distance, 12px) transparent",
          },
        },
      },
    },
  },
  plugins: [],
}
