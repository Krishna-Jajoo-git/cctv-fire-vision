/** @type {import('tailwindcss').Config} */
// Light theme (white background), by request. This file is the only place a colour is
// declared; components name tokens, never hex. The token names still start with
// "dark-" because every component already uses them; only the values changed, so the
// whole site (public pages and dashboard) flips together. Every value carries
// <alpha-value> so the existing /20 and /60 opacity classes still resolve.
const ink = (lightness, chroma, hue) => `oklch(${lightness}% ${chroma} ${hue} / <alpha-value>)`

export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        // White ground, then faint cool greys for raised and sunken areas.
        'dark-surface': ink(100, 0, 0),
        'dark-background': ink(100, 0, 0),
        'dark-surface-container-lowest': ink(100, 0, 0),
        'dark-surface-container-low': ink(98.4, 0.004, 250),
        'dark-surface-container': ink(97, 0.006, 250),
        'dark-surface-container-high': ink(94.6, 0.009, 250),
        'dark-surface-container-highest': ink(91.5, 0.012, 250),
        // Navy ink on white. Body text 16:1, secondary text 7.6:1.
        'dark-on-surface': ink(21, 0.04, 265),
        'dark-on-surface-variant': ink(44, 0.04, 257),
        'dark-outline': ink(62, 0.025, 255),
        'dark-outline-variant': ink(90, 0.012, 255),
        // One blue accent for actions and the current page (5.9:1 on white).
        'dark-primary': ink(52, 0.2, 27),
        'dark-on-primary': ink(100, 0, 0),
        'dark-primary-container': ink(50, 0.12, 240),
        'dark-on-primary-container': ink(100, 0, 0),
        'dark-tertiary': ink(50, 0.12, 240),
        'dark-on-tertiary': ink(100, 0, 0),
        'dark-tertiary-container': ink(50, 0.12, 240),
        'dark-on-tertiary-container': ink(100, 0, 0),
        // App state. Red and orange stay reserved for fire and smoke.
        success: ink(48, 0.13, 160),
        'on-success': ink(100, 0, 0),
        warning: ink(78, 0.16, 78),
        'on-warning': ink(22, 0.05, 60),
        critical: ink(52, 0.2, 27),
        'on-critical': ink(100, 0, 0),
      },
      fontFamily: {
        display: ['"Mona Sans"', 'ui-sans-serif', 'system-ui', 'sans-serif'],
        headline: ['"Mona Sans"', 'ui-sans-serif', 'system-ui', 'sans-serif'],
        title: ['"Mona Sans"', 'ui-sans-serif', 'system-ui', 'sans-serif'],
        body: ['"Mona Sans"', 'ui-sans-serif', 'system-ui', 'sans-serif'],
        label: ['"Mona Sans"', 'ui-sans-serif', 'system-ui', 'sans-serif'],
        mono: ['"Mona Sans"', 'ui-sans-serif', 'system-ui', 'sans-serif'],
      },
      // Soft corners for cards and buttons; pills stay fully round.
      borderRadius: {
        none: '0px',
        sm: '4px',
        DEFAULT: '6px',
        md: '8px',
        lg: '10px',
        xl: '14px',
        '2xl': '18px',
        '3xl': '24px',
        full: '9999px',
      },
      boxShadow: {
        // One elevation step for cards that need to lift off the white page.
        card: '0 1px 2px oklch(21% 0.04 265 / 0.06), 0 4px 16px oklch(21% 0.04 265 / 0.06)',
      },
    },
  },
  plugins: [],
}
