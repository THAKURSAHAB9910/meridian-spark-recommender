import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        sand: {
          50: "#FAF8F5",
          100: "#F3EFE9",
          200: "#E6DFD5",
          300: "#D4C9BA",
        },
        ink: {
          900: "#1A1816",
          700: "#3D3833",
          500: "#6E655D",
          400: "#8F857B",
        },
        terracotta: {
          50: "#FDF3EF",
          100: "#FAE2D8",
          500: "#C85A32",
          600: "#AE4823",
          700: "#8D3819",
        },
        sage: {
          50: "#EEF5F2",
          100: "#D6E8E1",
          500: "#2E6F5E",
          600: "#235749",
        },
        ochre: {
          50: "#FCF6E8",
          500: "#C98A2C",
        },
      },
      fontFamily: {
        serif: ["var(--font-fraunces)", "Georgia", "serif"],
        sans: ["var(--font-plus-jakarta)", "system-ui", "sans-serif"],
        mono: ["var(--font-jetbrains)", "ui-monospace", "monospace"],
      },
    },
  },
  plugins: [],
};

export default config;
