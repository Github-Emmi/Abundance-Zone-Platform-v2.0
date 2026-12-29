/** @type {import('tailwindcss').Config} */
module.exports = {
  darkMode: 'class',
  content: [
    './templates/**/*.html',
    './apps/**/templates/**/*.html',
  ],
  theme: {
    extend: {
      colors: {
        brand: {
          50: '#ecfdf5',
          100: '#d1fae5',
          500: '#10b981',
          600: '#059669',
          700: '#047857',
          900: '#064e3b',
        },
        ink: '#101828',
        canvas: '#f7f9fc',
      },
      boxShadow: {
        soft: '0 12px 40px rgba(16, 24, 40, 0.06)',
      },
      fontFamily: {
        sans: ['Inter', 'ui-sans-serif', 'system-ui'],
      },
    },
  },
  daisyui: {
    themes: [{ abundance: {
      primary: '#059669',
      'primary-content': '#ffffff',
      secondary: '#334155',
      accent: '#0ea5e9',
      neutral: '#182230',
      'base-100': '#ffffff',
      'base-200': '#f7f9fc',
      'base-300': '#e5eaf1',
      info: '#0284c7',
      success: '#059669',
      warning: '#d97706',
      error: '#dc2626',
    } }],
  },
  plugins: [require('daisyui')],
};
