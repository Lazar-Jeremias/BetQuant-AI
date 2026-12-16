/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        quant: {
          bg: '#060913',
          panel: '#0d1323',
          card: '#11192e',
          border: '#1e2b4a',
          accent: '#10b981',
          cyan: '#06b6d4',
        },
      },
    },
  },
  plugins: [],
};
