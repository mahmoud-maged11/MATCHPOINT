import type { Config } from 'tailwindcss'

export default {
  darkMode: ['class'],
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      fontFamily: { sans: ['DM Sans', 'sans-serif'], display: ['Manrope', 'sans-serif'] },
      colors: {
        background: 'hsl(var(--background))', foreground: 'hsl(var(--foreground))',
        card: 'hsl(var(--card))', primary: 'hsl(var(--primary))', secondary: 'hsl(var(--secondary))',
        muted: 'hsl(var(--muted))', accent: 'hsl(var(--accent))', border: 'hsl(var(--border))',
        input: 'hsl(var(--input))', ring: 'hsl(var(--ring))', destructive: 'hsl(var(--destructive))',
      },
      borderRadius: { xl: 'var(--radius)', lg: 'calc(var(--radius) - 2px)', md: 'calc(var(--radius) - 4px)' },
      boxShadow: { card: '0 24px 64px -34px rgba(31, 42, 79, .27)' },
    },
  },
  plugins: [],
} satisfies Config
