import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#17221f",
        forest: "#153e36",
        mint: "#b9e8d1",
        lime: "#c5f36b",
        paper: "#f6f7f2",
        muted: "#66736d",
        line: "#dfe7e2"
      },
      fontFamily: {
        sans: ["Arial", "Helvetica", "sans-serif"]
      }
    }
  },
  plugins: []
};

export default config;
