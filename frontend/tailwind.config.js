/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        wl: {
          bg: '#F4F3EF',
          card: '#FAF9F5',
          ink: '#111111',
          lime: '#C8FF00',
          cyan: '#00E5FF',
          orange: '#FF5500',
        },
      },
      fontFamily: {
        display: ['"Barlow Condensed"', 'Impact', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'monospace'],
        sans: ['"Space Grotesk"', 'system-ui', 'sans-serif'],
      },
      boxShadow: {
        brutal: '4px 4px 0px #111111',
        'brutal-lg': '6px 6px 0px #111111',
        'brutal-sm': '2px 2px 0px #111111',
      },
    },
  },
  plugins: [],
}
