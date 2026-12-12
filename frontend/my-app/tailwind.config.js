/** @type {import('tailwindcss').Config} */
// Hallmark theme: Midnight (by request). This file is the only place a colour is
// declared (Floor 1); components name tokens, never hex. Every value carries
// <alpha-value> so the existing /20 and /60 opacity classes still resolve.
const ink = (lightness, chroma, hue) => `oklch(${lightness}% ${chroma} ${hue} / <alpha-value>)`

export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        // Midnight ground: one hue (264) in steps of lightness, deepest to raised.
        'dark-surface': ink(14, 0.048, 264),
        'dark-background': ink(14, 0.048, 264),
        'dark-surface-container-lowest': ink(10.5, 0.04, 264),
        'dark-surface-container-low': ink(17, 0.05, 264),
        'dark-surface-container': ink(19, 0.052, 264),
        'dark-surface-container-high': ink(23, 0.055, 264),
        'dark-surface-container-highest': ink(27, 0.058, 264),
        // Cool white ink, never pure.
        'dark-on-surface': ink(95, 0.016, 250),
        'dark-on-surface-variant': ink(73, 0.04, 256),
        'dark-outline': ink(40, 0.06, 262),
        'dark-outline-variant': ink(30, 0.058, 264),
        // One azure signal, kept under 5% of the viewport.
        'dark-primary': ink(64, 0.22, 24),
        'dark-on-primary': ink(15, 0.04, 264),
        'dark-primary-container': ink(80, 0.11, 230),
        'dark-on-primary-container': ink(16, 0.05, 264),
        'dark-tertiary': ink(88, 0.05, 245),
        'dark-on-tertiary': ink(16, 0.05, 264),
        'dark-tertiary-container': ink(80, 0.11, 230),
        'dark-on-tertiary-container': ink(16, 0.05, 264),
        // App state. Fire and smoke are the only warm colours on the page.
        success: ink(74, 0.13, 168),
        'on-success': ink(16, 0.05, 264),
        warning: ink(80, 0.15, 78),
        'on-warning': ink(18, 0.05, 264),
        critical: ink(64, 0.22, 24),
        'on-critical': ink(15, 0.04, 264),
      },
      fontFamily: {
        display: ['"Mona Sans"', 'ui-sans-serif', 'system-ui', 'sans-serif'],
        headline: ['"Mona Sans"', 'ui-sans-serif', 'system-ui', 'sans-serif'],
        title: ['"Mona Sans"', 'ui-sans-serif', 'system-ui', 'sans-serif'],
        body: ['"Mona Sans"', 'ui-sans-serif', 'system-ui', 'sans-serif'],
        label: ['"Mona Sans"', 'ui-sans-serif', 'system-ui', 'sans-serif'],
        // Midnight allows no mono face; the measurement role keeps its name, set tabular.
        mono: ['"Mona Sans"', 'ui-sans-serif', 'system-ui', 'sans-serif'],
      },
      // Midnight is square end to end, so the radius scale is zeroed once here
      // rather than edited on every component.
      borderRadius: {
        none: '0px',
        sm: '0px',
        DEFAULT: '0px',
        md: '0px',
        lg: '0px',
        xl: '0px',
        '2xl': '0px',
        '3xl': '0px',
        full: '0px',
      },
    },
  },
  plugins: [],
}
