import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/generate': 'http://localhost:7899',
      '/health':   'http://localhost:7899',
      '/auth':     'http://localhost:7899',
    },
  },
})
