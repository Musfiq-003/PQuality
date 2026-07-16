/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          DEFAULT: "hsl(222 89% 55%)",
          foreground: "hsl(0 0% 100%)",
        },
      },
    },
  },
  plugins: [],
};
