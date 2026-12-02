import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          50: "#eef6ff",
          500: "#1d4ed8",
          600: "#1e40af",
          900: "#0f172a",
        },
      },
    },
  },
  plugins: [],
};

export default config;
