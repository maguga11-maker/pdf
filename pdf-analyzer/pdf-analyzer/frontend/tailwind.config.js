/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    './src/pages/**/*.{js,ts,jsx,tsx,mdx}',
    './src/components/**/*.{js,ts,jsx,tsx,mdx}',
    './src/app/**/*.{js,ts,jsx,tsx,mdx}',
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: ['IBM Plex Sans', 'sans-serif'],
        mono: ['IBM Plex Mono', 'monospace'],
      },
      colors: {
        brand: {
          50:  '#f0f4ff',
          100: '#dce6fd',
          200: '#b9cdfb',
          300: '#7fa8f7',
          400: '#4a7ff2',
          500: '#1a5ce8',
          600: '#1147c4',
          700: '#0f38a0',
          800: '#0c2d80',
          900: '#0a2268',
        },
        surface: '#f8f9fc',
        border: '#e2e6f0',
      },
    },
  },
  plugins: [],
}
