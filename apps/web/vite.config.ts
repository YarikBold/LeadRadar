import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

const apiTarget = process.env.LEADRADAR_DEV_API ?? 'http://127.0.0.1:8000'

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/ready': apiTarget,
      '/health': apiTarget,
      '/api': apiTarget,
    },
  },
})
