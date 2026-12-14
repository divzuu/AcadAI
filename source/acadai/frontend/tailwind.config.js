/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      fontFamily: {
        display: ['"Bricolage Grotesque"', 'ui-sans-serif', 'system-ui', 'sans-serif'],
        sans: ['"Instrument Sans"', 'ui-sans-serif', 'system-ui', 'sans-serif'],
      },
      colors: {
        ink: { DEFAULT: '#14213D', soft: '#3B4663', mute: '#667290' },
        paper: { DEFAULT: '#EEF1F7', card: '#FFFFFF', line: '#D9DFEB', sunk: '#E3E8F2' },
        brand: { DEFAULT: '#3446D3', dark: '#2636A8', tint: '#E6E9FB' },
        mark: '#FFE066',
        pen: { DEFAULT: '#D62839', tint: '#FCE6E8' },
        amberink: { DEFAULT: '#B45309', tint: '#FDEBD3' },
        pine: { DEFAULT: '#1F7A55', tint: '#DDF3E8' },
      },
    },
  },
  plugins: [],
}
