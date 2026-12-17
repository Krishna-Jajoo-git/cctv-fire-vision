/** @type {import('tailwindcss').Config} */
// Colour values live in src/index.css: light for the public site (:root) and dark for the
// signed-in console (.console). Components name tokens, never hex. Every value carries
// <alpha-value> so the /20 and /60 opacity classes still resolve.
const ink = (token) => `oklch(var(--c-${token}) / <alpha-value>)`

export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        // Grounds, from the page up to the most raised surface.
        'dark-surface': ink('dark-surface'),
        'dark-background': ink('dark-background'),
        'dark-surface-container-lowest': ink('dark-surface-container-lowest'),
        'dark-surface-container-low': ink('dark-surface-container-low'),
        'dark-surface-container': ink('dark-surface-container'),
        'dark-surface-container-high': ink('dark-surface-container-high'),
        'dark-surface-container-highest': ink('dark-surface-container-highest'),
        // Text and borders.
        'dark-on-surface': ink('dark-on-surface'),
        'dark-on-surface-variant': ink('dark-on-surface-variant'),
        'dark-outline': ink('dark-outline'),
        'dark-outline-variant': ink('dark-outline-variant'),
        // Accent for actions and the current page.
        'dark-primary': ink('dark-primary'),
        'dark-on-primary': ink('dark-on-primary'),
        'dark-primary-container': ink('dark-primary-container'),
        'dark-on-primary-container': ink('dark-on-primary-container'),
        'dark-tertiary': ink('dark-tertiary'),
        'dark-on-tertiary': ink('dark-on-tertiary'),
        'dark-tertiary-container': ink('dark-tertiary-container'),
        'dark-on-tertiary-container': ink('dark-on-tertiary-container'),
        // App state. Red and orange stay reserved for fire and smoke.
        success: ink('success'),
        'on-success': ink('on-success'),
        warning: ink('warning'),
        'on-warning': ink('on-warning'),
        critical: ink('critical'),
        'on-critical': ink('on-critical'),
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
