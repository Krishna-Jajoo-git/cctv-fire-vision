import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
// Vite DevTools is deliberately not enabled: it asked for an authorization
// prompt on every dev-server start and can read the filesystem and run commands.
export default defineConfig({
  plugins: [react()],
})
