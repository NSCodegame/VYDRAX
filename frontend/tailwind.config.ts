import type { Config } from 'tailwindcss';

const config: Config = {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        bg: {
          primary: '#0a0d14',
          secondary: '#0f1520',
          tertiary: '#161d2e',
          hover: '#1a2238',
        },
        border: {
          DEFAULT: '#1e2a40',
          subtle: '#162032',
        },
        accent: {
          green: '#00ff9d',
          red: '#ff3b3b',
          amber: '#ffb300',
          cyan: '#00d4ff',
        },
        text: {
          primary: '#e8eaf0',
          secondary: '#7a8499',
          muted: '#4a5470',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
        mono: ['JetBrains Mono', 'monospace'],
      },
      animation: {
        'fade-in': 'fadeIn 0.2s ease-out',
        'slide-in': 'slideIn 0.3s ease-out',
      },
      keyframes: {
        fadeIn: {
          '0%': { opacity: '0' },
          '100%': { opacity: '1' },
        },
        slideIn: {
          '0%': { transform: 'translateY(10px)', opacity: '0' },
          '100%': { transform: 'translateY(0)', opacity: '1' },
        },
      },
    },
  },
  plugins: [require('@tailwindcss/forms')],
};

export default config;
