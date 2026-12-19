/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'Segoe UI', 'Roboto', 'sans-serif'],
        mono: ['JetBrains Mono', 'ui-monospace', 'SFMono-Regular', 'Menlo', 'Monaco', 'Consolas', 'monospace'],
      },
      colors: {
        canvas: '#F6F8FA',
        surface: '#FFFFFF',
        border: {
          subtle: '#E5E7EB',
          strong: '#D1D5DB',
        },
        navy: {
          50: '#EEF2F9',
          100: '#D6E0F0',
          600: '#1D4ED8',
          700: '#1E3A8A',
          800: '#172E6B',
          900: '#0F172A',
        },
        teal: {
          muted: '#0F766E',
          soft: '#F0FDFA',
        },
      },
      boxShadow: {
        card: '0 1px 2px 0 rgba(15, 23, 42, 0.04)',
        popover: '0 8px 24px -4px rgba(15, 23, 42, 0.10)',
      },
    },
  },
  plugins: [],
};
